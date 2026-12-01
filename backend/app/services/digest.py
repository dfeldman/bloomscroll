"""Self-contained static HTML digest ("today's" items) — one shareable .html file.

Everything is inline: CSS, JS and images (data: URIs, downscaled, with a total size budget).
All text is escaped by Jinja autoescape; item HTML is re-sanitized with nh3 and post-processed.
"""
from __future__ import annotations

import base64
import logging
import math
import re
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

import nh3
from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader, select_autoescape
from PIL import features
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import selectinload

from ..models import Collection, Feed, Item, Subscription, User, subscription_collections
from .ebook import (
    encode_image,
    is_media_src,
    is_remote_src,
    load_image_sources,
    open_image,
    sub_color,
    sub_image_rel,
    sub_title,
    utcnow,
)

log = logging.getLogger(__name__)

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
IMAGE_BUDGET = 12 * 1024 * 1024  # bytes of data: URIs in the page
MAX_ITEMS = 400
MAX_FETCH = 300
HERO_WIDTH = 900
ART_WIDTH = 160

_env: Environment | None = None


def _jinja() -> Environment:
    global _env
    if _env is None:
        _env = Environment(
            loader=FileSystemLoader(str(TEMPLATE_DIR)),
            autoescape=select_autoescape(["html", "htm", "xml", "j2"], default=True, default_for_string=True),
            trim_blocks=True,
            lstrip_blocks=True,
        )
    return _env


# --------------------------------------------------------------------------- sanitizing

_NH3_TAGS = {
    "a", "abbr", "b", "blockquote", "br", "caption", "cite", "code", "dd", "del", "details", "div", "dl",
    "dt", "em", "figcaption", "figure", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "i", "img", "ins", "kbd",
    "li", "mark", "ol", "p", "pre", "q", "s", "samp", "small", "span", "strong", "sub", "summary", "sup",
    "table", "tbody", "td", "tfoot", "th", "thead", "time", "tr", "u", "ul",
}
_NH3_ATTRS = {
    "a": {"href", "title"},
    "img": {"src", "alt", "title"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan", "scope"},
    "ol": {"start", "reversed"},
    "abbr": {"title"},
    "time": {"datetime"},
    "blockquote": {"cite"},
}


def sanitize_for_digest(content: str | None) -> str:
    if not content:
        return ""
    try:
        return nh3.clean(
            content,
            tags=_NH3_TAGS,
            attributes=_NH3_ATTRS,
            url_schemes={"http", "https", "mailto"},
            link_rel="noopener noreferrer nofollow",
            strip_comments=True,
            clean_content_tags={"script", "style", "iframe", "noscript", "object", "embed", "form", "svg", "math",
                                "template", "textarea", "select", "button", "video", "audio"},
        )
    except Exception:  # noqa: BLE001  pragma: no cover
        return ""


def _hex(c: str | None) -> str | None:
    return c if c and re.fullmatch(r"#[0-9a-fA-F]{6}", c) else None


def _human_time(dt: datetime) -> str:
    return f"{dt.strftime('%b')} {dt.day}, {dt.strftime('%H:%M')} UTC"


def _long_date(dt: datetime) -> str:
    return f"{dt.strftime('%A')}, {dt.strftime('%B')} {dt.day}, {dt.year}"


def _rel(dt: datetime, now: datetime) -> str:
    secs = max(0, (now - dt).total_seconds())
    if secs < 3600:
        return f"{max(1, int(secs // 60))}m ago"
    if secs < 86400:
        return f"{int(secs // 3600)}h ago"
    return f"{int(secs // 86400)}d ago"


class _ImageBudget:
    def __init__(self, raw: dict[str, bytes], budget: int):
        self.raw, self.remaining = raw, budget
        self.cache: dict[tuple[str, int], str | None] = {}
        self.fmt = "webp" if features.check("webp") else "jpeg"
        self.exhausted = False
        self.dropped = 0

    def data_uri(self, src: str | None, width: int) -> str | None:
        if not src:
            return None
        key = (src, width)
        if key in self.cache:
            return self.cache[key]
        uri = None
        raw = self.raw.get(src)
        if raw and not self.exhausted:
            im = open_image(raw)
            enc = encode_image(im, max_width=width, fmt=self.fmt, quality=75) if im is not None else None
            if enc:
                data, mime = enc
                candidate = f"data:{mime};base64," + base64.b64encode(data).decode("ascii")
                if len(candidate) <= self.remaining:
                    self.remaining -= len(candidate)
                    uri = candidate
                else:
                    self.exhausted = True
        if raw and uri is None:
            self.dropped += 1
        self.cache[key] = uri
        return uri


# --------------------------------------------------------------------------- query


def _digest_rows(session, user: User, *, collection_ids, subscription_ids, since: datetime):
    q = (
        select(Item, Subscription)
        .join(Feed, Feed.id == Item.feed_id)
        .join(Subscription, and_(Subscription.feed_id == Item.feed_id, Subscription.user_id == user.id))
        .where(Item.published_at >= since)
        .options(selectinload(Item.feed), selectinload(Subscription.collections))
    )
    conds = []
    if collection_ids:
        member_sub_ids = select(subscription_collections.c.subscription_id).where(
            subscription_collections.c.collection_id.in_(collection_ids)
        )
        conds.append(Subscription.id.in_(member_sub_ids))
    if subscription_ids:
        conds.append(Subscription.id.in_(subscription_ids))
    if conds:
        q = q.where(or_(*conds))
    q = q.order_by(Item.published_at.desc(), Item.id.desc()).limit(MAX_ITEMS)
    return list(session.execute(q).all())


# --------------------------------------------------------------------------- build


def build_digest_html(session, user: User, *, collection_ids=None, subscription_ids=None, since=None, title=None,
                      theme="auto", tz=None) -> str:
    """`tz` (tzinfo) only affects the human date in the title (default: server local time)."""
    now = utcnow()
    local_today = datetime.now(tz) if tz is not None else datetime.now()
    if since is None:
        since = now - timedelta(hours=24)
    theme = theme if theme in ("light", "dark", "auto") else "auto"
    collection_ids = [int(c) for c in (collection_ids or [])]
    subscription_ids = [int(s) for s in (subscription_ids or [])]

    rows = _digest_rows(session, user, collection_ids=collection_ids, subscription_ids=subscription_ids, since=since)

    collections: list[Collection] = []
    if collection_ids:
        collections = list(session.scalars(
            select(Collection).where(Collection.user_id == user.id, Collection.id.in_(collection_ids))
            .order_by(Collection.position, Collection.name)
        ))
    coll_order = {c.id: i for i, c in enumerate(collections)}

    # ---- group into sections
    sections: dict[str, dict] = {}
    for item, sub in rows:
        feed = item.feed
        coll = None
        if collections:
            mine = sorted((c for c in sub.collections if c.id in coll_order), key=lambda c: coll_order[c.id])
            coll = mine[0] if mine else None
        if coll is not None:
            key = f"c{coll.id}"
            sec = sections.setdefault(key, {
                "key": key, "kind": "collection", "title": coll.name, "color": _hex(coll.color),
                "art_src": None, "order": (0, coll_order[coll.id], ""), "items": [], "sources": {},
            })
        else:
            key = f"s{sub.id}"
            t = sub_title(sub, feed)
            rel = sub_image_rel(sub, feed)
            sec = sections.setdefault(key, {
                "key": key, "kind": "feed", "title": t, "color": sub_color(sub, feed),
                "art_src": f"/media/{rel}" if rel else feed.image_remote_url,
                "order": (1, 0, t.lower()), "items": [], "sources": {},
                "site_url": feed.site_url if feed.site_url and is_remote_src(feed.site_url) else None,
            })
        sec["items"].append((item, sub))
        st = sub_title(sub, feed)
        sec["sources"].setdefault(sub.id, {"title": st, "rel": sub_image_rel(sub, feed),
                                           "remote": feed.image_remote_url, "color": sub_color(sub, feed)})

    if not collections:
        # feed sections: most recently updated first
        ordered = sorted(sections.values(), key=lambda s: s["items"][0][0].published_at, reverse=True)
    else:
        ordered = sorted(sections.values(), key=lambda s: s["order"])

    # ---- collect image sources in priority order (artwork, then per item hero + content)
    prepared: list[dict] = []
    wanted: list[str] = []

    def want(s: str | None):
        if s and (is_media_src(s) or is_remote_src(s)) and s not in wanted and len(wanted) < MAX_FETCH:
            wanted.append(s)

    sources_all: dict[int, dict] = {}
    for sec in ordered:
        for sid, src in sec["sources"].items():
            sources_all.setdefault(sid, src)
            src["art_src"] = f"/media/{src['rel']}" if src["rel"] else src["remote"]
            want(src["art_src"])
        want(sec["art_src"])
    for sec in ordered:
        for item, sub in sec["items"]:
            clean = sanitize_for_digest(item.content_html)
            soup = BeautifulSoup(clean, "html.parser")
            hero = f"/media/{item.image_path}" if item.image_path else item.image_remote_url
            imgs = soup.find_all("img")
            if not hero and imgs:
                hero = imgs[0].get("src")
            # don't repeat the hero inside the article body
            if imgs and hero and imgs[0].get("src") in (hero, item.image_remote_url):
                imgs[0].decompose()
                imgs = imgs[1:]
            want(hero)
            for im in imgs:
                want(im.get("src"))
            prepared.append({"sec": sec, "item": item, "sub": sub, "soup": soup, "hero": hero})

    raw = load_image_sources(wanted)
    budget = _ImageBudget(raw, IMAGE_BUDGET)

    for src in sources_all.values():
        src["art"] = budget.data_uri(src["art_src"], ART_WIDTH)
    for sec in ordered:
        sec["art"] = budget.data_uri(sec["art_src"], ART_WIDTH) if sec["art_src"] else None
        sec["cards"] = []
        sec["source_list"] = list(sec["sources"].values())

    for p in prepared:
        item, sub, soup, sec = p["item"], p["sub"], p["soup"], p["sec"]
        hero_uri = budget.data_uri(p["hero"], HERO_WIDTH)
        for im in soup.find_all("img"):
            uri = budget.data_uri(im.get("src"), HERO_WIDTH)
            if not uri:
                fig = im.find_parent("figure")
                (fig if fig is not None and not fig.get_text(strip=True) else im).decompose()
                continue
            im["src"] = uri
            im["loading"] = "lazy"
            im["decoding"] = "async"
            if not im.get("alt"):
                im["alt"] = ""
        for a in soup.find_all("a"):
            href = a.get("href") or ""
            if not href.lower().startswith(("http://", "https://", "mailto:")):
                a.attrs.pop("href", None)
            else:
                a["target"] = "_blank"
                a["rel"] = "noopener noreferrer nofollow"
        body_html = str(soup).strip()
        text = soup.get_text(" ", strip=True)
        words = item.word_count or len(text.split())
        excerpt = (item.excerpt or text or "").strip()
        if len(excerpt) > 280:
            excerpt = excerpt[:277].rsplit(" ", 1)[0] + "…"
        feed = item.feed
        pub = item.published_at or now
        src_info = sec["sources"][sub.id]
        sec["cards"].append({
            "id": item.id,
            "anchor": f"item-{item.id}",
            "title": (item.title or "").strip() or "Untitled",
            "url": item.url if item.url and is_remote_src(item.url) else None,
            "author": (item.author or "").strip() or None,
            "source": sub_title(sub, feed),
            "source_art": src_info.get("art"),
            "source_color": src_info.get("color") or _hex(item.image_color),
            "tint": _hex(item.image_color) or src_info.get("color"),
            "published_iso": pub.replace(microsecond=0).isoformat() + "Z",
            "published_human": _human_time(pub),
            "relative": _rel(pub, now),
            "excerpt": excerpt,
            "hero": hero_uri,
            "body": body_html,
            "has_body": bool(body_html) and (text.strip() != excerpt.strip() or bool(soup.find("img"))),
            "reading_minutes": max(1, math.ceil(words / 230)) if words else None,
            "podcast": bool(item.enclosure_url) and feed.kind == "podcast",
            "enclosure": item.enclosure_url if item.enclosure_url and is_remote_src(item.enclosure_url) else None,
            "search": " ".join([(item.title or ""), sub_title(sub, feed), item.author or "", excerpt]).lower(),
            "domain": urlparse(item.url).netloc.removeprefix("www.") if item.url else "",
        })

    sections_out = [s for s in ordered if s["cards"]]
    for i, s in enumerate(sections_out):
        s["anchor"] = f"section-{i + 1}"
    total = sum(len(s["cards"]) for s in sections_out)
    n_sources = len(sources_all)
    digest_title = (title or "").strip() or "The Daily Digest"
    if total:
        description = (f"{total} {'story' if total == 1 else 'stories'} from {n_sources} "
                       f"{'source' if n_sources == 1 else 'sources'} — "
                       + ", ".join(s["title"] for s in sections_out[:4])
                       + ("…" if len(sections_out) > 4 else ""))
    else:
        description = "Nothing new since the last digest."
    accent = next((c["tint"] for s in sections_out for c in s["cards"] if c["tint"]), None)

    tpl = _jinja().get_template("digest.html.j2")
    return tpl.render(
        title=digest_title,
        description=description,
        theme=theme,
        now_iso=now.replace(microsecond=0).isoformat() + "Z",
        date_long=_long_date(local_today),
        since_iso=since.replace(microsecond=0).isoformat() + "Z",
        since_human=_human_time(since),
        sections=sections_out,
        total=total,
        n_sources=n_sources,
        source_strip=[s for s in sources_all.values() if s.get("art")][:12],
        source_names=[s["title"] for s in sources_all.values()],
        accent=accent,
        user_name=user.name,
        images_dropped=budget.dropped,
    )
