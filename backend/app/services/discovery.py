"""Feed discovery: given a site or feed URL, find the feed(s)."""
from __future__ import annotations

import io
import logging
import re
from urllib.parse import urljoin, urlparse, urlunparse

import feedparser
import requests
from bs4 import BeautifulSoup

from ..config import Config

log = logging.getLogger(__name__)

MAX_FEED_BYTES = 40 * 1024 * 1024
FEED_TYPES = {
    "application/rss+xml": "rss",
    "application/atom+xml": "atom",
    "application/rdf+xml": "rss",
    "application/x-rss+xml": "rss",
    "application/x-atom+xml": "atom",
    "application/feed+json": "json",  # not supported by feedparser; ignored
    "application/xml": "xml",
    "text/xml": "xml",
}
COMMON_PATHS = ("/feed", "/rss", "/atom.xml", "/feed.xml", "/index.xml", "/rss.xml", "/feed/", "/atom",
                "/feeds/posts/default", "/?feed=rss2")
ACCEPT_FEED = ("application/rss+xml, application/atom+xml, application/rdf+xml;q=0.9, "
               "application/xml;q=0.8, text/xml;q=0.8, text/html;q=0.5, */*;q=0.3")


class FetchedDoc:
    def __init__(self, url: str, status: int, headers: dict, body: bytes):
        self.url = url
        self.status = status
        self.headers = headers
        self.body = body

    @property
    def content_type(self) -> str:
        return (self.headers.get("Content-Type") or self.headers.get("content-type") or "").split(";")[0].strip().lower()


def normalize_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        raise ValueError("empty url")
    if url.startswith("feed://"):
        url = "http://" + url[len("feed://"):]
    elif url.startswith("feed:"):
        url = url[len("feed:"):]
    if url.startswith("//"):
        url = "https:" + url
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url):
        url = "https://" + url
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.netloc:
        raise ValueError(f"unsupported url: {url}")
    netloc = p.netloc.lower()
    if (p.scheme == "http" and netloc.endswith(":80")) or (p.scheme == "https" and netloc.endswith(":443")):
        netloc = netloc.rsplit(":", 1)[0]
    path = p.path or "/"
    return urlunparse((p.scheme.lower(), netloc, path, p.params, p.query, ""))


def http_get(url: str, headers: dict | None = None, *, max_bytes: int = MAX_FEED_BYTES,
             timeout: float | None = None) -> FetchedDoc:
    """GET with our UA, a timeout and a body cap. Raises requests.RequestException."""
    h = {"User-Agent": Config.USER_AGENT, "Accept": ACCEPT_FEED, "Accept-Encoding": "gzip, deflate"}
    if headers:
        h.update(headers)
    to = timeout or Config.FETCH_TIMEOUT
    resp = requests.get(url, headers=h, timeout=(min(10, to), to), allow_redirects=True, stream=True)
    try:
        buf = io.BytesIO()
        if resp.status_code == 200:
            for chunk in resp.iter_content(128 * 1024):
                if chunk:
                    buf.write(chunk)
                    if buf.tell() > max_bytes:
                        raise requests.RequestException(f"response larger than {max_bytes // (1024 * 1024)} MB")
        return FetchedDoc(url=getattr(resp, "url", None) or url, status=resp.status_code,
                          headers=dict(resp.headers or {}), body=buf.getvalue())
    finally:
        try:
            resp.close()
        except Exception:
            pass


def looks_like_feed(doc: FetchedDoc) -> bool:
    ct = doc.content_type
    if any(t in ct for t in ("rss", "atom", "rdf", "xml")):
        return True
    head = doc.body[:2048].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if head.startswith(b"<?xml") or head.startswith(b"<rss") or head.startswith(b"<feed") or head.startswith(b"<rdf"):
        return b"<html" not in head
    return False


def parse_feed_bytes(doc: FetchedDoc, base: str | None = None):
    """feedparser on bytes (never lets feedparser fetch). `base` (default: final response URL)
    is what feedparser resolves relative guids/links against; refreshes pass the stored feed
    URL so guids stay stable even if redirects change."""
    headers = {"content-location": base or doc.url}
    ct = doc.headers.get("Content-Type") or doc.headers.get("content-type")
    if ct:
        headers["content-type"] = ct
    return feedparser.parse(io.BytesIO(doc.body), response_headers=headers,
                            resolve_relative_uris=False, sanitize_html=False)


def is_parsed_feed(parsed) -> bool:
    if not getattr(parsed, "version", None) and not parsed.get("entries"):
        return False
    if parsed.get("entries"):
        return True
    return bool(parsed.feed.get("title") or parsed.feed.get("link"))


def detect_kind(parsed) -> str:
    entries = parsed.get("entries") or []
    if not entries:
        ns = getattr(parsed, "namespaces", {}) or {}
        return "podcast" if any("itunes" in v for v in ns.values()) and parsed.feed.get("image") else "article"
    media = 0
    for e in entries:
        for enc in e.get("enclosures") or []:
            t = (enc.get("type") or "").lower()
            href = (enc.get("href") or "").lower().split("?")[0]
            if t.startswith(("audio/", "video/")) or href.endswith((".mp3", ".m4a", ".aac", ".ogg", ".opus", ".mp4", ".m4v", ".wav")):
                media += 1
                break
    if media * 2 > len(entries):
        return "podcast"
    ns = getattr(parsed, "namespaces", {}) or {}
    has_itunes = any("itunes.com" in v for v in ns.values())
    if has_itunes and media >= max(1, len(entries) // 3):
        return "podcast"
    return "article"


def _describe(url: str, parsed, title: str | None = None) -> dict:
    return {
        "url": url,
        "title": (parsed.feed.get("title") or title or "").strip() or None,
        "kind": detect_kind(parsed),
        "format": parsed.get("version") or None,
    }


def _try_feed(url: str) -> dict | None:
    try:
        doc = http_get(url)
    except (requests.RequestException, ValueError):
        return None
    if doc.status != 200 or not doc.body:
        return None
    if not looks_like_feed(doc):
        return None
    parsed = parse_feed_bytes(doc)
    if not is_parsed_feed(parsed):
        return None
    return _describe(doc.url, parsed)


def find_feed_links(html: bytes | str, base_url: str) -> list[tuple[str, str | None]]:
    """<link rel=alternate type=application/rss+xml|atom+xml> -> [(abs_url, title)]"""
    soup = BeautifulSoup(html, "html.parser")
    base_tag = soup.find("base", href=True)
    base = urljoin(base_url, base_tag["href"]) if base_tag else base_url
    out: list[tuple[str, str | None]] = []
    seen = set()
    for link in soup.find_all("link", href=True):
        rel = link.get("rel") or []
        if isinstance(rel, str):
            rel = rel.split()
        rel = [r.lower() for r in rel]
        typ = (link.get("type") or "").lower().strip()
        if "alternate" not in rel and "feed" not in rel:
            continue
        if typ not in FEED_TYPES or FEED_TYPES[typ] == "json":
            if not ("feed" in rel and not typ):
                continue
        href = urljoin(base, link["href"].strip())
        if href in seen:
            continue
        seen.add(href)
        out.append((href, (link.get("title") or "").strip() or None))
    # Comment feeds after main feeds
    out.sort(key=lambda t: 1 if re.search(r"comment", (t[1] or "") + t[0], re.I) else 0)
    return out


def discover_feeds(url: str) -> list[dict]:
    """[{url, title, kind, format}] ; url may be a feed or an HTML page."""
    try:
        url = normalize_url(url)
    except ValueError:
        return []
    try:
        doc = http_get(url)
    except (requests.RequestException, ValueError) as exc:
        log.info("discovery fetch failed for %s: %s", url, exc)
        doc = None

    if doc is not None and doc.status == 200 and doc.body:
        if looks_like_feed(doc):
            parsed = parse_feed_bytes(doc)
            if is_parsed_feed(parsed):
                return [_describe(doc.url, parsed)]
        # HTML page: declared alternates
        links = find_feed_links(doc.body, doc.url)
        results: list[dict] = []
        seen_urls: set[str] = set()
        for href, title in links[:8]:
            found = _try_feed(href)
            if found and found["url"] not in seen_urls:
                if title and not found["title"]:
                    found["title"] = title
                seen_urls.add(found["url"])
                results.append(found)
        if results:
            return results
        base = doc.url
    elif doc is None:
        return []  # site unreachable: don't hammer it with guesses
    else:
        base = url

    # Common paths, relative to the site root (and to the given path if it is not the root)
    p = urlparse(base)
    root = f"{p.scheme}://{p.netloc}"
    candidates: list[str] = []
    if p.path and p.path not in ("", "/"):
        prefix = root + p.path.rstrip("/")
        candidates += [prefix + cp for cp in ("/feed", "/rss", "/feed.xml", "/index.xml", "/atom.xml")]
    candidates += [root + cp for cp in COMMON_PATHS]
    tried = set()
    for c in candidates:
        if c in tried:
            continue
        tried.add(c)
        found = _try_feed(c)
        if found:
            return [found]
    return []
