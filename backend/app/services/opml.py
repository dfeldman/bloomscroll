"""OPML 2.0 import / export of a user's subscriptions and collections."""
from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from urllib.parse import urlparse

from lxml import etree
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from ..models import Collection, Feed, Subscription, User

log = logging.getLogger(__name__)

OPML_TITLE = "BloomScroll subscriptions"


def display_title(sub: Subscription) -> str:
    return sub.custom_title or (sub.feed.title if sub.feed else None) or (sub.feed.url if sub.feed else "") or ""


def _user_subscriptions(session, user: User) -> list[Subscription]:
    return list(
        session.scalars(
            select(Subscription)
            .where(Subscription.user_id == user.id)
            .options(selectinload(Subscription.feed), selectinload(Subscription.collections))
            .order_by(Subscription.position, Subscription.id)
        )
    )


def _user_collections(session, user: User) -> list[Collection]:
    return list(
        session.scalars(
            select(Collection).where(Collection.user_id == user.id).order_by(Collection.position, Collection.name)
        )
    )


# --------------------------------------------------------------------------- export


def _feed_outline(parent: ET.Element, sub: Subscription) -> None:
    title = display_title(sub)
    attrs = {"type": "rss", "text": title, "title": title, "xmlUrl": sub.feed.url}
    if sub.feed.site_url:
        attrs["htmlUrl"] = sub.feed.site_url
    ET.SubElement(parent, "outline", attrs)


def export_opml(session, user: User) -> str:
    subs = _user_subscriptions(session, user)
    collections = _user_collections(session, user)

    root = ET.Element("opml", {"version": "2.0"})
    head = ET.SubElement(root, "head")
    ET.SubElement(head, "title").text = OPML_TITLE
    ET.SubElement(head, "dateCreated").text = format_datetime(datetime.now(timezone.utc), usegmt=True)
    ET.SubElement(head, "ownerName").text = user.name
    body = ET.SubElement(root, "body")

    for coll in collections:
        members = [s for s in subs if any(c.id == coll.id for c in s.collections)]
        if not members:
            # keep empty collections so they survive a round trip
            ET.SubElement(body, "outline", {"text": coll.name, "title": coll.name})
            continue
        folder = ET.SubElement(body, "outline", {"text": coll.name, "title": coll.name})
        for s in members:
            _feed_outline(folder, s)

    for s in subs:
        if not s.collections:
            _feed_outline(body, s)

    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


# --------------------------------------------------------------------------- import


class OPMLParseError(ValueError):
    pass


def _attrs(el) -> dict[str, str]:
    return {str(k).lower(): (v or "").strip() for k, v in el.attrib.items() if isinstance(k, str)}


def _localname(el) -> str:
    tag = el.tag if isinstance(el.tag, str) else ""
    return tag.rsplit("}", 1)[-1].lower()


def parse_opml(data: bytes) -> tuple[dict[str, dict], list[str], list[dict]]:
    """Return ({url: {title, folders:set}}, ordered folder names, errors)."""
    if not data or not data.strip():
        raise OPMLParseError("Empty file")
    parser = etree.XMLParser(recover=True, resolve_entities=False, no_network=True, huge_tree=False)
    try:
        root = etree.fromstring(data, parser)
    except (etree.XMLSyntaxError, ValueError) as e:
        raise OPMLParseError(f"Not an OPML document: {e}") from e
    if root is None:
        raise OPMLParseError("Not an OPML document")

    # find body (tolerate namespaces / odd case); fall back to any outline elements
    body = None
    for el in root.iter():
        if _localname(el) == "body":
            body = el
            break
    start = body if body is not None else root
    has_outline = any(_localname(el) == "outline" for el in start.iter())
    if not has_outline:
        raise OPMLParseError("No outlines found in OPML document")

    feeds: dict[str, dict] = {}
    folders: list[str] = []
    errors: list[dict] = []

    def walk(el, folder: str | None):
        for child in el:
            if _localname(child) != "outline":
                # e.g. stray wrapper elements: descend
                if isinstance(child.tag, str):
                    walk(child, folder)
                continue
            a = _attrs(child)
            url = a.get("xmlurl") or a.get("xml_url") or a.get("feedurl") or (a.get("url") if a.get("type", "").lower() in ("rss", "atom", "feed") else None)
            name = a.get("title") or a.get("text") or None
            if url:
                url = url.strip()
                p = urlparse(url)
                if p.scheme.lower() == "feed":
                    url = url[5:].lstrip("/") if not url.lower().startswith("feed:http") else url[5:]
                    if not url.lower().startswith("http"):
                        url = "https://" + url
                    p = urlparse(url)
                if p.scheme.lower() not in ("http", "https") or not p.netloc:
                    errors.append({"url": url, "message": "Unsupported or invalid feed URL"})
                    continue
                entry = feeds.setdefault(url, {"title": None, "folders": set()})
                if name and not entry["title"]:
                    entry["title"] = name[:512]
                if folder:
                    entry["folders"].add(folder)
                # some exporters nest feeds under feeds: treat children in the same folder
                if len(child):
                    walk(child, folder)
            elif len(child):  # folder (url-less outlines without children are ignored)
                fname = (name or "").strip()[:120] or None
                if fname and fname.lower() not in (f.lower() for f in folders):
                    folders.append(fname)
                walk(child, fname or folder)

    walk(start, None)
    return feeds, folders, errors


def _get_or_create_collection(session, user: User, name: str, cache: dict[str, Collection]) -> tuple[Collection, bool]:
    key = name.lower()
    if key in cache:
        return cache[key], False
    coll = session.scalars(
        select(Collection).where(Collection.user_id == user.id, func.lower(Collection.name) == key)
    ).first()
    created = False
    if coll is None:
        max_pos = session.scalar(select(func.max(Collection.position)).where(Collection.user_id == user.id))
        coll = Collection(user_id=user.id, name=name, position=(max_pos or 0) + 1)
        session.add(coll)
        session.flush()
        created = True
    cache[key] = coll
    return coll, created


def _fallback_ensure_feed(session, url: str, *, fetch: bool = False, title: str | None = None) -> Feed:
    feed = session.scalars(select(Feed).where(Feed.url == url)).first()
    if feed is None:
        feed = Feed(url=url, title=title, next_fetch_at=datetime.now(timezone.utc).replace(tzinfo=None))
        session.add(feed)
        session.flush()
    return feed


def import_opml(session, user: User, data: bytes) -> dict:
    """Import subscriptions from OPML. Commits (so background fetches can see the feeds).
    Raises OPMLParseError if the document is unusable."""
    feeds, folders, errors = parse_opml(data)

    try:
        from . import fetcher  # lazily: written by BE-FETCH

        ensure_feed = fetcher.ensure_feed
        refresh_async = getattr(fetcher, "refresh_feeds_async", None)
    except ImportError:  # pragma: no cover - only before fetcher exists
        log.warning("fetcher unavailable; creating bare feed rows")
        ensure_feed, refresh_async = _fallback_ensure_feed, None

    cache: dict[str, Collection] = {}
    collections_created = 0
    for name in folders:
        _, created = _get_or_create_collection(session, user, name, cache)
        collections_created += int(created)

    existing = {
        s.feed_id: s
        for s in session.scalars(
            select(Subscription).where(Subscription.user_id == user.id).options(selectinload(Subscription.collections))
        )
    }
    max_pos = session.scalar(select(func.max(Subscription.position)).where(Subscription.user_id == user.id)) or 0

    imported = skipped = 0
    new_feed_ids: list[int] = []
    for url, info in feeds.items():
        try:
            with session.begin_nested():
                feed = ensure_feed(session, url, fetch=False, title=info["title"])
                session.flush()
        except Exception as e:  # noqa: BLE001 - report per-feed errors
            errors.append({"url": url, "message": str(e) or e.__class__.__name__})
            continue
        sub = existing.get(feed.id)
        if sub is None:
            max_pos += 1
            sub = Subscription(user_id=user.id, feed_id=feed.id, position=max_pos, prefs={})
            if info["title"] and feed.title and info["title"] != feed.title:
                sub.custom_title = info["title"]
            session.add(sub)
            session.flush()
            existing[feed.id] = sub
            imported += 1
            if feed.last_fetched_at is None and feed.id not in new_feed_ids:
                new_feed_ids.append(feed.id)
        else:
            skipped += 1
        for fname in sorted(info["folders"]):
            coll, created = _get_or_create_collection(session, user, fname, cache)
            collections_created += int(created)
            if all(c.id != coll.id for c in sub.collections):
                sub.collections.append(coll)

    session.commit()
    if new_feed_ids and refresh_async is not None:
        try:
            refresh_async(new_feed_ids)
        except Exception:  # pragma: no cover
            log.exception("could not queue refresh of imported feeds")

    return {
        "imported": imported,
        "skipped": skipped,
        "collections_created": collections_created,
        "errors": errors,
    }
