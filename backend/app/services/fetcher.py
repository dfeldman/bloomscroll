"""Feed fetching: conditional GET -> feedparser -> upsert items -> cache images.

Transaction phases in refresh_feed (keeps SQLite write locks short):
  1. HTTP + parse (no DB writes)
  2. upsert items + feed bookkeeping -> COMMIT
  3. download images (no DB transaction open)
  4. store image paths -> COMMIT
  5. ai.on_new_items(new_ids)
"""
from __future__ import annotations

import hashlib
import html as _html
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ExpiredGuid, Feed, Item, utcnow
from ..settings import get_system_setting
from . import images as images_svc
from .discovery import (
    FetchedDoc,
    detect_kind,
    find_feed_links,
    http_get,
    is_parsed_feed,
    looks_like_feed,
    normalize_url,
    parse_feed_bytes,
    discover_feeds,
)
from .sanitize import html_to_text, is_tracking_image, make_excerpt, sanitize_html, word_count
from .tags import attach_tags

log = logging.getLogger(__name__)

MAX_TAGS_PER_ITEM = 6
MAX_ITEM_IMAGES_PER_REFRESH = 30
IMAGE_WORKERS = 4
MAX_BACKOFF_MINUTES = 24 * 60
LOCK_WAIT_SECONDS = 120


class FetchError(Exception):
    pass


@dataclass
class RefreshResult:
    new_items: int
    error: str | None


# ------------------------------------------------------------------ module state

_app = None  # Flask app captured by start_scheduler / set_app
_executor: ThreadPoolExecutor | None = None
_executor_workers = 0
_executor_lock = threading.Lock()
_inflight: set[int] = set()
_inflight_lock = threading.Lock()
_feed_locks: dict[int, threading.Lock] = {}
_feed_locks_guard = threading.Lock()
_favicon_attempts: dict[int, float] = {}
_content_hashes: dict[int, dict[str, str]] = {}  # feed_id -> guid -> hash of raw entry (skip unchanged)


def set_app(app) -> None:
    global _app
    _app = app


def _resolve_app():
    try:
        from flask import current_app

        return current_app._get_current_object()
    except RuntimeError:
        return _app


def _in_app_context(app, fn, *args, **kwargs):
    if app is None:
        return fn(*args, **kwargs)
    try:
        from flask import has_app_context

        if has_app_context():
            return fn(*args, **kwargs)
    except Exception:  # pragma: no cover
        pass
    with app.app_context():
        return fn(*args, **kwargs)


def _feed_lock(feed_id: int) -> threading.Lock:
    with _feed_locks_guard:
        lock = _feed_locks.get(feed_id)
        if lock is None:
            lock = _feed_locks[feed_id] = threading.Lock()
        return lock


# ------------------------------------------------------------------ parsing helpers


def parse_duration(value: Any) -> int | None:
    """itunes:duration in all its forms: '1:02:03', '62:03', '3723', '3723.5', '1h 2m 3s'."""
    if value is None:
        return None
    s = str(value).strip().lower()
    if not s:
        return None
    try:
        if ":" in s:
            parts = [p.strip() for p in s.split(":")]
            if len(parts) > 3 or any(not re.fullmatch(r"\d+(\.\d+)?", p) for p in parts):
                return None
            total = 0.0
            for p in parts:
                total = total * 60 + float(p)
            secs = int(round(total))
        elif re.fullmatch(r"\d+(\.\d+)?", s):
            secs = int(round(float(s)))
        else:
            m = re.fullmatch(r"(?:(\d+)\s*h(?:ours?|rs?)?)?\s*(?:(\d+)\s*m(?:in(?:utes?)?)?)?\s*(?:(\d+)\s*s(?:ec(?:onds?)?)?)?", s)
            if not m or not any(m.groups()):
                return None
            h, mi, se = (int(g) if g else 0 for g in m.groups())
            secs = h * 3600 + mi * 60 + se
    except (ValueError, OverflowError):
        return None
    if secs <= 0 or secs > 7 * 24 * 3600:
        return None
    return secs


def _to_int(value: Any) -> int | None:
    if value is None:
        return None
    m = re.match(r"\s*(\d+)", str(value))
    if not m:
        return None
    try:
        n = int(m.group(1))
    except ValueError:
        return None
    return n if 0 < n < 2**31 else None


def _struct_to_dt(t) -> datetime | None:
    if not t:
        return None
    try:
        return datetime(*t[:6])  # feedparser normalises *_parsed to UTC
    except (TypeError, ValueError, OverflowError):
        return None


def _abs_url(url: str | None, base: str | None) -> str | None:
    if not url:
        return None
    url = url.strip()
    if not url:
        return None
    if url.startswith("//"):
        return "https:" + url
    if base and not urlparse(url).scheme:
        try:
            return urljoin(base, url)
        except ValueError:
            return None
    if urlparse(url).scheme not in ("http", "https"):
        return None
    return url


def _clip(s: str | None, n: int) -> str | None:
    if s is None:
        return None
    s = s.strip()
    return s[:n] if s else None


def _channel_itunes_image(body: bytes) -> str | None:
    """feedparser lets <image> overwrite <itunes:image>; read the channel-level itunes:image
    directly from the document head (before the first item)."""
    head = body[:400_000]
    m = re.search(rb"<(item|entry)[\s>]", head)
    if m:
        head = head[: m.start()]
    m = re.search(rb"<itunes:image[^>]*\shref\s*=\s*[\"']([^\"']+)[\"']", head, re.I)
    if m:
        return _html.unescape(m.group(1).decode("utf-8", "replace")).strip()
    m = re.search(rb"<itunes:image[^>]*>\s*(https?://[^<\s]+)\s*</itunes:image>", head, re.I)
    if m:
        return _html.unescape(m.group(1).decode("utf-8", "replace")).strip()
    return None


def _is_media_enclosure(enc: dict) -> bool:
    t = (enc.get("type") or "").lower()
    href = (enc.get("href") or "").lower().split("?")[0]
    return t.startswith(("audio/", "video/")) or (
        not t and href.endswith((".mp3", ".m4a", ".aac", ".ogg", ".opus", ".mp4", ".m4v", ".wav"))
    )


def _is_image_url(url: str, typ: str | None = None, medium: str | None = None) -> bool:
    if medium:
        return medium.lower() == "image"
    if typ:
        return typ.lower().startswith("image/") and "svg" not in typ.lower()
    path = urlparse(url).path.lower()
    return path.endswith((".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"))


def _first_content_image(content_html: str) -> str | None:
    if not content_html or "<img" not in content_html:
        return None
    for m in re.finditer(r"<img\b[^>]*>", content_html, re.I):
        tag = m.group(0)
        src_m = re.search(r'\ssrc="([^"]+)"', tag)
        if not src_m:
            continue
        src = _html.unescape(src_m.group(1))
        if not src.startswith(("http://", "https://")) or src.lower().split("?")[0].endswith(".svg"):
            continue
        w = re.search(r'\swidth="(\d+)', tag)
        h = re.search(r'\sheight="(\d+)', tag)
        if (w and int(w.group(1)) < 120) or (h and int(h.group(1)) < 80):
            continue  # icons, emoji, avatars
        if is_tracking_image(src):
            continue
        if re.search(r"(emoji|gravatar\.com|/avatar|smilies|/icons?/|badge|button)", src, re.I):
            continue
        return src
    return None


def _image_caption(content_html: str) -> str | None:
    """For image-only posts (e.g. webcomics) use the image's title/alt text as excerpt."""
    m = re.search(r'<img\b[^>]*\s(?:title|alt)="([^"]+)"', content_html or "")
    return make_excerpt(_html.unescape(m.group(1))) if m else None


def _entry_image(entry, content_html: str, base: str | None) -> str | None:
    for th in entry.get("media_thumbnail") or []:
        u = _abs_url(th.get("url"), base)
        if u:
            return u
    for mc in entry.get("media_content") or []:
        u = _abs_url(mc.get("url"), base)
        if u and _is_image_url(u, mc.get("type"), mc.get("medium")):
            return u
    for enc in entry.get("enclosures") or []:
        u = _abs_url(enc.get("href"), base)
        if u and (enc.get("type") or "").lower().startswith("image/"):
            return u
    img = entry.get("image")
    if isinstance(img, dict) and img.get("href"):
        u = _abs_url(img.get("href"), base)
        if u:
            return u
    return _first_content_image(content_html)


def _entry_raw_content(entry) -> tuple[str, bool]:
    """Returns (raw html, is_full_content). Prefers content:encoded / atom content over summary."""
    best = None
    for c in entry.get("content") or []:
        val = c.get("value") or ""
        if not val.strip():
            continue
        if (c.get("type") or "").lower() == "text/plain":
            val = _plain_to_html(val)
        if best is None or len(val) > len(best):
            best = val
    summary = entry.get("summary") or ""
    sd = entry.get("summary_detail") or {}
    if summary and (sd.get("type") or "").lower() == "text/plain":
        summary = _plain_to_html(summary)
    if best and len(html_to_text(best)) >= len(html_to_text(summary)) * 0.6:
        return best, True
    if best and not summary:
        return best, True
    return (summary or best or ""), False


def _plain_to_html(text: str) -> str:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    return "".join("<p>" + _html.escape(p).replace("\n", "<br>") + "</p>" for p in paras)


def _guid_for(entry) -> str | None:
    gid = (entry.get("id") or entry.get("guid") or "").strip()
    if not gid:
        gid = (entry.get("link") or "").strip()
    if not gid:
        title = (entry.get("title") or "").strip()
        pub = dict.get(entry, "published") or dict.get(entry, "updated") or ""
        if not title and not pub:
            # last resort: hash the content
            raw = (entry.get("summary") or "") + "".join(c.get("value", "") for c in entry.get("content") or [])
            if not raw.strip():
                return None
            return "sha1:" + hashlib.sha1(raw.encode("utf-8", "replace")).hexdigest()
        gid = "sha1:" + hashlib.sha1(f"{title}{pub}".encode("utf-8", "replace")).hexdigest()
    if len(gid) > 2000:
        gid = "sha1:" + hashlib.sha1(gid.encode("utf-8", "replace")).hexdigest()
    return gid


def _entry_hash(entry) -> str:
    h = hashlib.sha1()
    for key in ("title", "link", "summary", "updated", "published", "itunes_duration", "author"):
        h.update(str(dict.get(entry, key) or "").encode("utf-8", "replace"))
        h.update(b"\x00")
    for c in entry.get("content") or []:
        h.update((c.get("value") or "").encode("utf-8", "replace"))
    for enc in entry.get("enclosures") or []:
        h.update(str(enc.get("href")).encode("utf-8", "replace"))
    for th in (entry.get("media_thumbnail") or []) + (entry.get("media_content") or []):
        h.update(str(th.get("url")).encode("utf-8", "replace"))
    return h.hexdigest()


def _friendly_error(exc: BaseException) -> str:
    if isinstance(exc, FetchError):
        return str(exc)
    if isinstance(exc, requests.Timeout):
        return "Timed out while fetching the feed"
    if isinstance(exc, requests.exceptions.SSLError):
        return "TLS/SSL error while connecting"
    if isinstance(exc, requests.ConnectionError):
        return "Could not connect to the server"
    if isinstance(exc, requests.TooManyRedirects):
        return "Too many redirects"
    if isinstance(exc, requests.RequestException):
        return f"Fetch failed: {exc}"[:500]
    return f"{type(exc).__name__}: {exc}"[:500]


_HTTP_REASONS = {401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 410: "Gone",
                 429: "Too Many Requests", 500: "Server Error", 502: "Bad Gateway",
                 503: "Service Unavailable", 504: "Gateway Timeout"}


# ------------------------------------------------------------------ settings helpers


def _interval_minutes(session: Session, feed: Feed) -> int:
    v = feed.fetch_interval_minutes
    if not v:
        v = get_system_setting(session, "default_fetch_interval_minutes") or 60
    try:
        return max(5, int(v))
    except (TypeError, ValueError):
        return 60


def _retention_days(session: Session, feed: Feed) -> int:
    v = feed.retention_days
    if v is None:
        v = get_system_setting(session, "retention_days")
    try:
        return max(0, int(v or 0))
    except (TypeError, ValueError):
        return 0


def _backoff_minutes(interval: int, error_count: int) -> int:
    n = max(1, error_count)
    return int(min(MAX_BACKOFF_MINUTES, max(15, interval) * (2 ** min(n - 1, 10))))


# ------------------------------------------------------------------ entry -> fields


@dataclass
class _Entry:
    guid: str
    published: datetime
    raw: Any
    hash: str
    fields: dict = field(default_factory=dict)
    tags: list = field(default_factory=list)


_GUID_RE = re.compile(rb"<guid\b([^>]*)>\s*(?:<!\[CDATA\[)?\s*(.*?)\s*(?:\]\]>)?\s*</guid>", re.I | re.S)


def _parse(doc: FetchedDoc, base: str):
    """parse_feed_bytes + drop item links that feedparser invented from opaque <guid>s.

    A <guid> without isPermaLink="false" is promoted to the entry link and resolved against the
    feed URL, so "abc123" or "tag:..." becomes a made-up https://site/abc123. Keep links only when
    the raw guid really was an absolute http(s) URL."""
    parsed = parse_feed_bytes(doc, base=base)
    try:
        opaque: set[str] = set()
        for attrs, raw in _GUID_RE.findall(doc.body or b""):
            if re.search(rb"ispermalink\s*=\s*[\"']false", attrs, re.I):
                continue
            text = _html.unescape(raw.decode("utf-8", "replace")).strip()
            if text and not text.lower().startswith(("http://", "https://")):
                opaque.add(urljoin(base, text))
                opaque.add(text)
        if opaque:
            for entry in parsed.get("entries") or []:
                if entry.get("guidislink") and (entry.get("link") or "") in opaque:
                    entry["link"] = ""
    except Exception:  # noqa: BLE001 - never fail a refresh over this cleanup
        log.debug("opaque guid cleanup failed", exc_info=True)
    return parsed


def _build_fields(e: _Entry, feed: Feed, base_default: str | None) -> None:
    entry = e.raw
    link = _abs_url(entry.get("link"), base_default)
    base = link or base_default
    raw_html, _full = _entry_raw_content(entry)
    content_html = sanitize_html(raw_html, base) if raw_html else ""
    text = html_to_text(content_html)
    title = html_to_text(entry.get("title") or "") or None
    author = None
    if entry.get("author"):
        author = html_to_text(entry.get("author"))
    elif entry.get("authors"):
        names = [a.get("name") for a in entry.get("authors") if a.get("name")]
        author = ", ".join(names) or None
    enc_url = enc_type = None
    enc_len = None
    for enc in entry.get("enclosures") or []:
        if _is_media_enclosure(enc):
            enc_url = _abs_url(enc.get("href"), base)
            enc_type = _clip(enc.get("type"), 128)
            enc_len = _to_int(enc.get("length"))
            break
    if not title:
        title = make_excerpt(content_html, 90) or None
    tags = []
    for t in entry.get("tags") or []:
        term = t.get("term") or t.get("label")
        if term and term not in tags:
            tags.append(term)
        if len(tags) >= MAX_TAGS_PER_ITEM:
            break
    e.tags = tags
    e.fields = dict(
        url=_clip(link, 2048),
        title=_clip(title, 1024),
        author=_clip(author, 512),
        content_html=content_html or None,
        excerpt=make_excerpt(content_html) or _image_caption(content_html) or None,
        word_count=word_count(text),
        image_remote_url=_clip(_entry_image(entry, content_html, base), 2048),
        updated_at=_struct_to_dt(dict.get(entry, "updated_parsed")),
        enclosure_url=_clip(enc_url, 2048),
        enclosure_type=enc_type,
        enclosure_length=enc_len,
        duration_seconds=parse_duration(entry.get("itunes_duration")),
        episode_number=_to_int(entry.get("itunes_episode")),
        season_number=_to_int(entry.get("itunes_season")),
    )


# ------------------------------------------------------------------ public API


def ensure_feed(session: Session, url: str, *, fetch: bool = True, title: str | None = None) -> Feed:
    """Normalize url; reuse existing Feed by url; if url is HTML, discover the first feed;
    when fetch=True do the initial refresh and raise FetchError if nothing parseable.
    With fetch=False just create the row with next_fetch_at=now."""
    try:
        url = normalize_url(url)
    except ValueError as exc:
        raise FetchError(str(exc)) from exc

    existing = session.execute(select(Feed).where(Feed.url == url)).scalar_one_or_none()
    if existing is not None:
        return existing

    if not fetch:
        feed = Feed(url=url, title=_clip(title, 512), next_fetch_at=utcnow())
        session.add(feed)
        session.flush()
        return feed

    try:
        doc = http_get(url)
    except (requests.RequestException, ValueError) as exc:
        raise FetchError(_friendly_error(exc)) from exc
    if doc.status != 200:
        raise FetchError(f"HTTP {doc.status} {_HTTP_REASONS.get(doc.status, '')}".strip())

    feed_url = url
    prefetched: FetchedDoc | None = None
    preparsed = None  # parse result reused by the initial refresh (big feeds take seconds to parse)
    first = _parse(doc, base=url) if looks_like_feed(doc) else None
    if first is not None and is_parsed_feed(first):
        prefetched, preparsed = doc, first
        try:
            final = normalize_url(doc.url)
        except ValueError:
            final = url
        if final != url:
            # Redirected (e.g. http -> https): reuse a Feed already stored under the final URL
            # instead of creating a duplicate of the same feed.
            ex = session.execute(select(Feed).where(Feed.url == final)).scalar_one_or_none()
            if ex is not None:
                return ex
            if final.split("://", 1)[1] == url.split("://", 1)[1]:
                feed_url = final  # pure scheme upgrade: store the canonical https URL
                preparsed = None  # guids must resolve against the stored URL: re-parse
    else:
        candidates = [u for u, _t in find_feed_links(doc.body, doc.url)]
        found = None
        for cand in candidates[:5]:
            try:
                cand = normalize_url(cand)
            except ValueError:
                continue
            ex = session.execute(select(Feed).where(Feed.url == cand)).scalar_one_or_none()
            if ex is not None:
                return ex
            try:
                cdoc = http_get(cand)
            except (requests.RequestException, ValueError):
                continue
            cparsed = _parse(cdoc, base=cand) if cdoc.status == 200 and looks_like_feed(cdoc) else None
            if cparsed is not None and is_parsed_feed(cparsed):
                found, prefetched, preparsed = cand, cdoc, cparsed
                break
        if found is None:
            disc = discover_feeds(doc.url) if not candidates else []
            if not disc:
                raise FetchError("No RSS or Atom feed found at this address")
            found = normalize_url(disc[0]["url"])
            ex = session.execute(select(Feed).where(Feed.url == found)).scalar_one_or_none()
            if ex is not None:
                return ex
        feed_url = found

    feed = Feed(url=feed_url, title=_clip(title, 512), next_fetch_at=utcnow())
    session.add(feed)
    session.flush()
    try:
        result = _refresh(session, feed, force=True, prefetched=prefetched, new_feed=True, preparsed=preparsed)
    except FetchError:
        _discard_new_feed(session, feed)
        raise
    if result.error:
        _discard_new_feed(session, feed)
        raise FetchError(result.error)
    return feed


def _discard_new_feed(session: Session, feed: Feed) -> None:
    try:
        if feed in session:
            session.delete(feed)
            session.flush()
    except Exception:  # pragma: no cover
        session.rollback()


def refresh_feed(session: Session, feed: Feed, *, force: bool = False) -> RefreshResult:
    """Fetch + upsert. Commits the session (new items must be visible to background AI)."""
    return _refresh(session, feed, force=force)


def _refresh(session: Session, feed: Feed, *, force: bool = False, prefetched: FetchedDoc | None = None,
             new_feed: bool = False, preparsed=None) -> RefreshResult:
    if feed.id is None:
        session.flush()
    feed_id = feed.id
    lock = _feed_lock(feed_id)
    if not lock.acquire(timeout=LOCK_WAIT_SECONDS):
        return RefreshResult(0, "A refresh of this feed is already in progress")
    try:
        return _refresh_locked(session, feed, force=force, prefetched=prefetched, new_feed=new_feed,
                               preparsed=preparsed)
    finally:
        lock.release()


def _record_failure(session: Session, feed: Feed, message: str, *, commit: bool) -> RefreshResult:
    now = utcnow()
    feed.last_fetched_at = now
    feed.last_error = message[:2000]
    feed.error_count = (feed.error_count or 0) + 1
    feed.next_fetch_at = now + timedelta(minutes=_backoff_minutes(_interval_minutes(session, feed), feed.error_count))
    if commit:
        session.commit()
    else:
        session.flush()
    log.info("feed %s (%s) failed: %s", feed.id, feed.url, message)
    return RefreshResult(0, message)


def _refresh_locked(session: Session, feed: Feed, *, force: bool, prefetched: FetchedDoc | None,
                    new_feed: bool, preparsed=None) -> RefreshResult:
    app = _resolve_app()
    feed_id = feed.id
    commit_errors = not new_feed

    # ---------------- phase 1: HTTP + parse
    try:
        if prefetched is not None:
            doc = prefetched
        else:
            headers = {}
            if not force:
                if feed.etag:
                    headers["If-None-Match"] = feed.etag
                if feed.last_modified:
                    headers["If-Modified-Since"] = feed.last_modified
            doc = http_get(feed.url, headers)
        if doc.status == 304:
            now = utcnow()
            feed.last_fetched_at = now
            feed.last_success_at = now
            feed.last_error = None
            feed.error_count = 0
            feed.next_fetch_at = now + timedelta(minutes=_interval_minutes(session, feed))
            session.commit()
            return RefreshResult(0, None)
        if doc.status != 200:
            raise FetchError(f"HTTP {doc.status} {_HTTP_REASONS.get(doc.status, '')}".strip())
        if not doc.body:
            raise FetchError("Empty response from server")
        parsed = preparsed if preparsed is not None and doc is prefetched else _parse(doc, base=feed.url)
        if not is_parsed_feed(parsed):
            if not looks_like_feed(doc):
                raise FetchError("The address returned a web page, not an RSS or Atom feed")
            exc = parsed.get("bozo_exception")
            raise FetchError(f"Could not parse feed: {exc}" if exc else "Could not parse feed")
    except Exception as exc:  # noqa: BLE001 - recorded on the feed
        if not isinstance(exc, (FetchError, requests.RequestException, ValueError)):
            log.exception("unexpected error fetching %s", feed.url)
        if new_feed:
            raise FetchError(_friendly_error(exc)) from exc
        return _record_failure(session, feed, _friendly_error(exc), commit=commit_errors)

    # ---------------- phase 2: upsert
    try:
        new_ids, image_jobs, artwork_job, favicon_job = _apply(session, feed, doc, parsed)
        session.commit()
    except Exception as exc:  # noqa: BLE001
        log.exception("error storing feed %s", feed.url)
        session.rollback()
        _content_hashes.pop(feed_id, None)
        if new_feed:
            raise FetchError(_friendly_error(exc)) from exc
        try:
            feed = session.get(Feed, feed_id) or feed
            return _record_failure(session, feed, _friendly_error(exc), commit=True)
        except Exception:  # pragma: no cover
            session.rollback()
            return RefreshResult(0, _friendly_error(exc))

    # ---------------- phase 3+4: images (outside any write transaction)
    if new_feed:
        # Subscribing is synchronous (API budget ~20s): only the feed artwork is cached inline.
        # Item thumbnails (up to 30 downloads) and, when there is artwork, the favicon lookup
        # (site page + icon) are cached right afterwards on the fetch pool; until then the API
        # serves the remote image URLs, as documented.
        deferred_favicon = favicon_job if (artwork_job or feed.image_path) else None
        if image_jobs or deferred_favicon:
            _cache_images_async(app, feed_id, image_jobs, deferred_favicon)
            image_jobs = []
            if deferred_favicon:
                favicon_job = None
    try:
        _cache_images(session, feed, app, image_jobs, artwork_job, favicon_job)
    except Exception:  # noqa: BLE001 - images are best effort
        log.warning("image caching failed for feed %s", feed.url, exc_info=True)
        session.rollback()

    # ---------------- phase 5: AI hook
    if new_ids:
        try:
            from . import ai  # written concurrently by BE-AI

            ai.on_new_items(list(new_ids))
        except ImportError:
            pass
        except Exception:  # noqa: BLE001
            log.warning("ai.on_new_items failed", exc_info=True)
    return RefreshResult(len(new_ids), None)


def _apply(session: Session, feed: Feed, doc: FetchedDoc, parsed):
    now = utcnow()
    pf = parsed.feed
    feed_base = feed.url

    # ---- feed metadata
    title = html_to_text(pf.get("title") or "")
    if title:
        feed.title = title[:512]
    site = _abs_url(pf.get("link"), feed_base)
    if site:
        feed.site_url = site[:2048]
    desc = html_to_text(pf.get("subtitle") or pf.get("description") or pf.get("itunes_summary") or "")
    feed.description = desc[:4000] or feed.description
    author = pf.get("author") or pf.get("itunes_author") or (pf.get("publisher") if isinstance(pf.get("publisher"), str) else None)
    if author:
        feed.author = html_to_text(author)[:512]
    lang = pf.get("language")
    if lang:
        feed.language = lang.strip()[:32]
    if parsed.get("version"):
        feed.format = parsed.get("version")[:32]
    if detect_kind(parsed) == "podcast":
        feed.kind = "podcast"  # only upgrade; never auto-downgrade (avoids flicker)
    elif not feed.kind:
        feed.kind = "article"
    feed.etag = _clip(doc.headers.get("ETag") or doc.headers.get("etag"), 512)
    feed.last_modified = _clip(doc.headers.get("Last-Modified") or doc.headers.get("last-modified"), 128)

    # ---- entries (light pass)
    entries: list[_Entry] = []
    seen: set[str] = set()
    for idx, raw in enumerate(parsed.get("entries") or []):
        guid = _guid_for(raw)
        if not guid or guid in seen:
            continue
        seen.add(guid)
        pub = _struct_to_dt(dict.get(raw, "published_parsed")) or _struct_to_dt(dict.get(raw, "updated_parsed")) \
            or _struct_to_dt(dict.get(raw, "created_parsed"))
        if pub is None:
            pub = now - timedelta(seconds=idx)  # keep document order
        elif pub > now:
            pub = now
        entries.append(_Entry(guid=guid, published=pub, raw=raw, hash=_entry_hash(raw)))

    guids = [e.guid for e in entries]
    existing: dict[str, Item] = {}
    tombstones: set[str] = set()
    for i in range(0, len(guids), 500):
        chunk = guids[i:i + 500]
        for it in session.execute(select(Item).where(Item.feed_id == feed.id, Item.guid.in_(chunk))).scalars():
            existing[it.guid] = it
        tombstones.update(session.execute(
            select(ExpiredGuid.guid).where(ExpiredGuid.feed_id == feed.id, ExpiredGuid.guid.in_(chunk))
        ).scalars())

    retention = _retention_days(session, feed)
    cutoff = now - timedelta(days=retention) if retention > 0 else None
    min_items = int(get_system_setting(session, "min_items_per_feed") or 0)
    newest = sorted(entries, key=lambda e: e.published, reverse=True)
    exempt = {e.guid for e in newest[:min_items]}

    hashes = _content_hashes.setdefault(feed.id, {})
    base_default = feed.site_url or feed.url
    new_items: list[tuple[Item, _Entry]] = []
    changed_images: list[Item] = []
    for e in entries:
        item = existing.get(e.guid)
        if item is not None:
            if hashes.get(e.guid) == e.hash:
                continue
            hashes[e.guid] = e.hash
            if cutoff and e.published < cutoff and e.guid not in exempt:
                continue
            _build_fields(e, feed, base_default)
            for k, v in e.fields.items():
                if k == "image_remote_url":
                    if v and v != item.image_remote_url:
                        item.image_remote_url = v
                        changed_images.append(item)
                    continue
                if v is None and k in ("updated_at",):
                    continue
                if getattr(item, k) != v:
                    setattr(item, k, v)
            continue
        if e.guid in tombstones:
            continue
        if cutoff and e.published < cutoff and e.guid not in exempt:
            continue
        _build_fields(e, feed, base_default)
        item = Item(feed_id=feed.id, guid=e.guid, published_at=e.published, created_at=now, **e.fields)
        session.add(item)
        new_items.append((item, e))
        hashes[e.guid] = e.hash

    if new_items:
        session.flush()
        for item, e in new_items:
            if e.tags:
                try:
                    attach_tags(session, item, e.tags, source="feed")
                except Exception:  # noqa: BLE001 - tags are best effort
                    log.debug("tagging failed for item %s", item.id, exc_info=True)

    # ---- bookkeeping
    feed.last_fetched_at = now
    feed.last_success_at = now
    feed.last_error = None
    feed.error_count = 0
    feed.next_fetch_at = now + timedelta(minutes=_interval_minutes(session, feed))

    # ---- image jobs (done after commit)
    jobs = sorted([it for it, _ in new_items if it.image_remote_url], key=lambda it: it.published_at, reverse=True)
    jobs = jobs[:MAX_ITEM_IMAGES_PER_REFRESH]
    jobs += [it for it in changed_images if it not in jobs][:10]
    image_jobs = [(it.id, it.image_remote_url) for it in jobs]

    artwork_url = _channel_itunes_image(doc.body)
    if not artwork_url:
        img = pf.get("image")
        if isinstance(img, dict):
            artwork_url = img.get("href") or img.get("url")
    if not artwork_url:
        artwork_url = pf.get("logo")
    artwork_url = _abs_url(artwork_url, feed_base)
    artwork_job = None
    if artwork_url and (artwork_url != feed.image_remote_url or not feed.image_path):
        artwork_job = artwork_url

    favicon_job = None
    if not feed.favicon_path:
        last = _favicon_attempts.get(feed.id)
        if last is None or time.time() - last > 24 * 3600:
            favicon_job = {"icon": _abs_url(pf.get("icon"), feed_base), "site": feed.site_url}
    return [it.id for it, _ in new_items], image_jobs, artwork_job, favicon_job


def _find_favicon_urls(icon: str | None, site: str | None) -> list[str]:
    urls: list[str] = []
    if icon:
        urls.append(icon)
    if site:
        try:
            doc = http_get(site, {"Accept": "text/html,*/*;q=0.5"}, max_bytes=2 * 1024 * 1024, timeout=10)
            if doc.status == 200 and doc.body:
                from bs4 import BeautifulSoup

                soup = BeautifulSoup(doc.body[:500_000], "html.parser")
                cands = []
                for link in soup.find_all("link", href=True):
                    rel = link.get("rel") or []
                    rel = [r.lower() for r in (rel.split() if isinstance(rel, str) else rel)]
                    if "icon" in rel or "apple-touch-icon" in rel:
                        size = 0
                        m = re.match(r"(\d+)x\d+", link.get("sizes") or "")
                        if m:
                            size = int(m.group(1))
                        if "apple-touch-icon" in rel:
                            size = max(size, 180)
                        href = _abs_url(link["href"], doc.url)
                        if href and not href.lower().split("?")[0].endswith(".svg"):
                            cands.append((size, href))
                # prefer something >= 32px but not giant
                cands.sort(key=lambda c: (c[0] < 32, abs(c[0] - 128)))
                urls += [c[1] for c in cands[:3]]
        except (requests.RequestException, ValueError):
            pass
        p = urlparse(site)
        if p.scheme and p.netloc:
            urls.append(f"{p.scheme}://{p.netloc}/favicon.ico")
    out, seen = [], set()
    for u in urls:
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    return out


def _cache_images(session: Session, feed: Feed, app, image_jobs, artwork_job, favicon_job) -> None:
    results: dict[int, images_svc.CachedImage] = {}
    if image_jobs:
        def work(job):
            item_id, url = job
            return item_id, _in_app_context(app, images_svc.cache_remote_image, url, "items", 1000)

        with ThreadPoolExecutor(max_workers=min(IMAGE_WORKERS, len(image_jobs))) as pool:
            for item_id, cached in pool.map(work, image_jobs):
                if cached:
                    results[item_id] = cached

    artwork = None
    if artwork_job:
        artwork = _in_app_context(app, images_svc.cache_remote_image, artwork_job, "feeds", 600)

    favicon = None
    if favicon_job:
        _favicon_attempts[feed.id] = time.time()
        for u in _find_favicon_urls(favicon_job.get("icon"), favicon_job.get("site")):
            favicon = _in_app_context(app, images_svc.cache_remote_image, u, "favicons", 64)
            if favicon:
                break

    if not (results or artwork or favicon):
        return
    if results:
        for it in session.execute(select(Item).where(Item.id.in_(list(results)))).scalars():
            c = results[it.id]
            it.image_path = c.path
            it.image_color = c.color
    if artwork:
        feed.image_remote_url = artwork_job[:2048]
        feed.image_path = artwork.path
        feed.image_color = artwork.color
    if favicon:
        feed.favicon_path = favicon.path
        if not feed.image_color and favicon.color:
            feed.image_color = favicon.color
    session.commit()


def _cache_images_async(app, feed_id: int, image_jobs: list, favicon_job: dict | None) -> None:
    """Run deferred image caching on the fetch pool (tracked in _inflight like a refresh)."""
    with _inflight_lock:
        owner = feed_id not in _inflight  # don't clear the marker of a refresh queued meanwhile
        _inflight.add(feed_id)

    def run():
        from ..db import session_scope

        with session_scope() as s:
            feed = s.get(Feed, feed_id)
            if feed is not None:
                fav = favicon_job if not feed.favicon_path else None
                _cache_images(s, feed, app, image_jobs, None, fav)

    def job():
        try:
            _in_app_context(app, run)
        except Exception:  # noqa: BLE001 - best effort
            log.warning("deferred image caching failed for feed %s", feed_id, exc_info=True)
        finally:
            if owner:
                with _inflight_lock:
                    _inflight.discard(feed_id)

    try:
        _get_executor(_executor_workers or 4).submit(job)
    except RuntimeError:  # executor shut down (interpreter exit)
        if owner:
            with _inflight_lock:
                _inflight.discard(feed_id)


# ------------------------------------------------------------------ background


def _get_executor(workers: int) -> ThreadPoolExecutor:
    global _executor, _executor_workers
    with _executor_lock:
        if _executor is None or workers != _executor_workers:
            old = _executor
            _executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="bloomscroll-fetch")
            _executor_workers = workers
            if old is not None:
                old.shutdown(wait=False)
        return _executor


def _worker(app, feed_id: int) -> None:
    from ..db import session_scope

    def run():
        with session_scope() as s:
            feed = s.get(Feed, feed_id)
            if feed is None:
                return  # deleted, or created by a request that has not committed yet
            refresh_feed(s, feed)

    try:
        _in_app_context(app, run)
    except Exception:  # noqa: BLE001
        log.exception("background refresh of feed %s failed", feed_id)
    finally:
        with _inflight_lock:
            _inflight.discard(feed_id)


def refresh_feeds_async(feed_ids: list[int] | None = None) -> int:
    """Queue feeds for background refresh (None = all feeds). Returns count queued."""
    from ..db import session_scope

    app = _resolve_app()
    if app is None:
        log.warning("refresh_feeds_async called without a Flask app; media dir falls back to Config")
    with session_scope() as s:
        if feed_ids is None:
            feed_ids = list(s.execute(select(Feed.id).order_by(Feed.next_fetch_at.is_(None).desc(), Feed.next_fetch_at)).scalars())
        try:
            workers = max(1, min(16, int(get_system_setting(s, "max_concurrent_fetches") or 4)))
        except (TypeError, ValueError):
            workers = 4
    if not feed_ids:
        return 0
    executor = _get_executor(workers)
    queued = 0
    for fid in feed_ids:
        with _inflight_lock:
            if fid in _inflight:
                continue
            _inflight.add(fid)
        try:
            executor.submit(_worker, app, fid)
            queued += 1
        except RuntimeError:  # executor shut down (interpreter exit)
            with _inflight_lock:
                _inflight.discard(fid)
    return queued


def inflight_feed_ids() -> set[int]:
    with _inflight_lock:
        return set(_inflight)
