"""EPUB export of a user's unread items (one chapter per item, grouped by feed).

Also hosts the small image-loading helpers shared with digest.py (owned by BE-EXPORT).
"""
from __future__ import annotations

import html
import io
import logging
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Comment
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import selectinload

from ..config import Config
from ..models import Feed, Item, ItemState, Subscription, User, subscription_collections

log = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 8 * 1024 * 1024  # per downloaded image
MAX_IMAGES = 150
IMAGE_TIMEOUT = 10
IMAGE_WORKERS = 6


# =========================================================================== shared helpers


def media_dir() -> Path:
    try:
        from flask import current_app, has_app_context

        if has_app_context():
            return Path(current_app.config["MEDIA_DIR"])
    except Exception:  # pragma: no cover
        pass
    return Path(Config.MEDIA_DIR)


def user_agent() -> str:
    return Config.USER_AGENT


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def sub_title(sub: Subscription | None, feed: Feed) -> str:
    return (sub.custom_title if sub else None) or feed.title or feed.url


def sub_image_rel(sub: Subscription | None, feed: Feed) -> str | None:
    return (sub.custom_image_path if sub else None) or feed.image_path


def sub_color(sub: Subscription | None, feed: Feed) -> str | None:
    c = (sub.custom_image_color if sub else None) or feed.image_color
    return c if c and re.fullmatch(r"#[0-9a-fA-F]{6}", c) else None


def read_media_file(rel: str, mdir: Path | None = None) -> bytes | None:
    """Read a file below MEDIA_DIR (rel may start with /media/). Path traversal safe."""
    rel = rel.split("?", 1)[0].split("#", 1)[0]
    if rel.startswith("/media/"):
        rel = rel[len("/media/"):]
    rel = rel.lstrip("/")
    if not rel:
        return None
    base = (mdir or media_dir()).resolve()
    try:
        target = (base / rel).resolve()
        target.relative_to(base)
    except (ValueError, OSError):
        return None
    if not target.is_file():
        return None
    try:
        if target.stat().st_size > MAX_IMAGE_BYTES * 4:
            return None
        return target.read_bytes()
    except OSError:
        return None


def download(url: str, max_bytes: int = MAX_IMAGE_BYTES) -> bytes | None:
    try:
        resp = requests.get(url, timeout=IMAGE_TIMEOUT, stream=True, headers={"User-Agent": user_agent()})
    except Exception:  # noqa: BLE001
        return None
    try:
        if getattr(resp, "status_code", 200) >= 400:
            return None
        buf = bytearray()
        for chunk in resp.iter_content(64 * 1024):
            if not chunk:
                continue
            buf.extend(chunk)
            if len(buf) > max_bytes:
                return None
        return bytes(buf) or None
    except Exception:  # noqa: BLE001
        return None
    finally:
        try:
            resp.close()
        except Exception:  # noqa: BLE001
            pass


def is_media_src(src: str) -> bool:
    return src.startswith("/media/")


def is_remote_src(src: str) -> bool:
    p = urlparse(src)
    return p.scheme in ("http", "https") and bool(p.netloc)


def load_image_sources(srcs: list[str], workers: int = IMAGE_WORKERS) -> dict[str, bytes]:
    """Fetch many image sources (/media/... from disk, http(s) remotely, concurrently).
    Returns {src: raw bytes} for the ones that worked. Never raises."""
    out: dict[str, bytes] = {}
    mdir = media_dir()  # resolve on the calling thread (needs app context)
    remote: list[str] = []
    for s in dict.fromkeys(srcs):
        if is_media_src(s):
            data = read_media_file(s, mdir)
            if data:
                out[s] = data
        elif is_remote_src(s):
            remote.append(s)
    if remote:
        with ThreadPoolExecutor(max_workers=max(1, min(workers, len(remote)))) as ex:
            for s, data in zip(remote, ex.map(download, remote)):
                if data:
                    out[s] = data
    return out


def open_image(raw: bytes) -> Image.Image | None:
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
        if getattr(im, "is_animated", False):
            im.seek(0)
        return ImageOps.exif_transpose(im) or im
    except Exception:  # noqa: BLE001
        return None


def _has_alpha(im: Image.Image) -> bool:
    return im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)


def encode_image(im: Image.Image, *, max_width: int, fmt: str = "auto", quality: int = 80) -> tuple[bytes, str] | None:
    """Downscale to max_width and encode. fmt: 'auto' (PNG if alpha else JPEG), 'jpeg', 'webp'.
    Returns (bytes, mime)."""
    try:
        if im.width > max_width:
            h = max(1, round(im.height * max_width / im.width))
            im = im.resize((max_width, h), Image.LANCZOS)
        out = io.BytesIO()
        if fmt == "webp":
            im = im.convert("RGBA" if _has_alpha(im) else "RGB")
            im.save(out, "WEBP", quality=quality, method=4)
            return out.getvalue(), "image/webp"
        if fmt == "auto" and _has_alpha(im):
            im = im.convert("RGBA")
            im.save(out, "PNG", optimize=True)
            return out.getvalue(), "image/png"
        if _has_alpha(im):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            rgba = im.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        im.save(out, "JPEG", quality=quality, optimize=True, progressive=True)
        return out.getvalue(), "image/jpeg"
    except Exception:  # noqa: BLE001
        return None


# --------------------------------------------------------------------------- html cleaning

DROP_TAGS = {
    "script", "style", "iframe", "frame", "frameset", "form", "input", "button", "select", "textarea",
    "object", "embed", "applet", "noscript", "link", "meta", "base", "svg", "math", "canvas", "video",
    "audio", "source", "track", "template", "head", "title", "dialog", "portal",
}
ALLOWED_TAGS = {
    "p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "blockquote", "pre", "code",
    "em", "strong", "b", "i", "u", "s", "sub", "sup", "a", "img", "figure", "figcaption", "table",
    "thead", "tbody", "tfoot", "tr", "td", "th", "caption", "div", "span", "dl", "dt", "dd", "abbr",
    "cite", "q", "small", "mark", "del", "ins", "kbd", "samp", "var", "aside", "section", "article",
    "details", "summary", "time",
}
ALLOWED_ATTRS = {
    "a": {"href", "title"},
    "img": {"src", "alt", "title"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan", "scope"},
    "ol": {"start", "reversed"},
    "abbr": {"title"},
    "time": {"datetime"},
    "blockquote": {"cite"},
    "q": {"cite"},
}


def _safe_href(href: str) -> bool:
    h = href.strip().lower()
    return h.startswith(("http://", "https://", "mailto:")) or (h.startswith("#") and len(h) > 1)


def clean_html_soup(content: str | None) -> BeautifulSoup:
    """Strict allowlist cleaning of (already sanitized) item HTML. Returns a soup fragment."""
    soup = BeautifulSoup(content or "", "html.parser")
    for c in soup.find_all(string=lambda t: isinstance(t, Comment)):
        c.extract()
    for el in soup.find_all(list(DROP_TAGS)):
        if not getattr(el, "decomposed", False):
            el.decompose()
    for el in list(soup.find_all(True)):
        if getattr(el, "decomposed", False) or el.parent is None:
            continue
        name = (el.name or "").lower()
        if name == "picture":
            el.unwrap()
            continue
        if name not in ALLOWED_TAGS:
            el.unwrap()
            continue
        allowed = ALLOWED_ATTRS.get(name, set())
        for attr in list(el.attrs):
            if attr.lower() not in allowed:
                del el.attrs[attr]
        if name == "a":
            href = el.get("href")
            if href and not _safe_href(href):
                del el.attrs["href"]
        if name == "img":
            src = (el.get("src") or "").strip()
            if not src:
                el.decompose()
                continue
            el["src"] = src
    return soup


def to_xhtml_fragment(soup: BeautifulSoup) -> str:
    """Serialize a soup fragment as well-formed XHTML (via lxml)."""
    from lxml import etree
    from lxml import html as lhtml

    markup = str(soup).strip()
    if not markup:
        return ""
    try:
        frag = lhtml.fragment_fromstring(markup, create_parent="div")
    except Exception:  # noqa: BLE001
        return f"<p>{html.escape(soup.get_text(' ', strip=True))}</p>"
    for el in frag.iter():
        if not isinstance(el.tag, str):
            continue
        for k in list(el.attrib):
            if ":" in k or not re.fullmatch(r"[A-Za-z_][\w.-]*", k):
                del el.attrib[k]
    for el in list(frag.iter()):
        if isinstance(el.tag, str) and not re.fullmatch(r"[A-Za-z][\w.-]*", el.tag):
            el.drop_tag()
    out = etree.tostring(frag, method="xml", encoding="unicode")
    # strip the wrapper <div> created above
    out = re.sub(r"^<div>", "", out)
    out = re.sub(r"</div>$", "", out)
    if out == "<div/>":
        return ""
    return out


# =========================================================================== query


def unread_items(session, user: User, *, subscription_id=None, collection_id=None, kind=None, limit=200):
    """[(Item, Subscription)] of the user's unread items — the newest `limit`."""
    q = (
        select(Item, Subscription)
        .join(Feed, Feed.id == Item.feed_id)
        .join(Subscription, and_(Subscription.feed_id == Item.feed_id, Subscription.user_id == user.id))
        .outerjoin(ItemState, and_(ItemState.item_id == Item.id, ItemState.user_id == user.id))
        .where(or_(ItemState.item_id.is_(None), ItemState.read.is_(False)))
        .options(selectinload(Item.feed))
    )
    if subscription_id is not None:
        q = q.where(Subscription.id == int(subscription_id))
    if collection_id is not None:
        q = q.join(
            subscription_collections, subscription_collections.c.subscription_id == Subscription.id
        ).where(subscription_collections.c.collection_id == int(collection_id))
    if kind:
        q = q.where(Feed.kind == kind)
    q = q.order_by(Item.published_at.desc(), Item.id.desc())
    if limit:
        q = q.limit(max(1, int(limit)))
    return list(session.execute(q).all())


# =========================================================================== EPUB

BOOK_CSS = """
@namespace epub "http://www.idpf.org/2007/ops";
html { font-size: 100%; }
body { font-family: Georgia, "Iowan Old Style", "Palatino Linotype", Palatino, "Times New Roman", serif;
  line-height: 1.55; margin: 0 4%; color: #1d1b19; text-align: left; hyphens: auto; -webkit-hyphens: auto;
  widows: 2; orphans: 2; }
h1, h2, h3, h4, h5, h6 { line-height: 1.2; font-weight: bold; page-break-after: avoid; break-after: avoid;
  hyphens: none; -webkit-hyphens: none; }
p { margin: 0 0 0.9em 0; }
a { color: #8a3b12; text-decoration: none; }
img { max-width: 100%; height: auto; }
figure { margin: 1.2em 0; text-align: center; page-break-inside: avoid; break-inside: avoid; }
figcaption { font-size: 0.85em; color: #6b645c; font-style: italic; margin-top: 0.4em; }
blockquote { margin: 1em 0 1em 0.4em; padding-left: 1em; border-left: 3px solid #d9cfc4; color: #4a443e;
  font-style: italic; }
pre, code, kbd, samp { font-family: "SF Mono", Menlo, Consolas, monospace; font-size: 0.85em; }
pre { white-space: pre-wrap; word-wrap: break-word; background: #f5f1ec; padding: 0.8em; border-radius: 4px; }
table { border-collapse: collapse; margin: 1em 0; font-size: 0.9em; }
td, th { border: 1px solid #d9cfc4; padding: 0.3em 0.5em; vertical-align: top; }
hr { border: none; border-top: 1px solid #d9cfc4; margin: 2em 20%; }

.item-header { margin: 1.5em 0 1.4em 0; padding-bottom: 1em; border-bottom: 1px solid #e3dad0; }
.kicker { font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif; font-size: 0.72em;
  letter-spacing: 0.12em; text-transform: uppercase; color: #a24a1a; margin: 0 0 0.6em 0; }
.item-header h1 { font-size: 1.65em; margin: 0 0 0.5em 0; }
.byline { font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif; font-size: 0.8em;
  color: #6b645c; margin: 0; }
.hero { margin: 0 0 1.4em 0; }
.content { margin-bottom: 2em; }
.original { font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif; font-size: 0.8em;
  border-top: 1px solid #e3dad0; padding-top: 0.8em; margin-top: 2em; color: #6b645c; }

.titlepage { text-align: center; margin-top: 12%; }
.titlepage .brand { font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif; letter-spacing: 0.3em;
  text-transform: uppercase; font-size: 0.75em; color: #a24a1a; }
.titlepage h1 { font-size: 2.2em; margin: 0.4em 0 0.3em 0; }
.titlepage .meta { color: #6b645c; font-style: italic; margin-bottom: 2.4em; }
.feeds { text-align: left; margin: 0 auto; max-width: 30em; padding: 0; list-style: none; }
.feeds li { border-top: 1px solid #e3dad0; padding: 0.5em 0; display: block; }
.feeds .count { float: right; color: #6b645c; font-family: -apple-system, "Helvetica Neue", Arial, sans-serif;
  font-size: 0.85em; }
.feed-section h1 { font-size: 1.8em; margin-top: 30%; text-align: center; }
.feed-section p { text-align: center; color: #6b645c; font-style: italic; }
"""

_FONT_CANDIDATES_BOLD = [
    "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSerif-Bold.ttf",
]
_FONT_CANDIDATES_REG = [
    "/System/Library/Fonts/Supplemental/Georgia Italic.ttf",
    "/System/Library/Fonts/Supplemental/Georgia.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/usr/share/fonts/dejavu/DejaVuSerif.ttf",
]


def _font(candidates: list[str], size: int):
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except Exception:  # noqa: BLE001
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # pragma: no cover - old Pillow
        return ImageFont.load_default()


def _hex_to_rgb(c: str | None, default: tuple[int, int, int]) -> tuple[int, int, int]:
    if c and re.fullmatch(r"#[0-9a-fA-F]{6}", c):
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]
    return default


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int, max_lines: int = 4) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,;: ") + "…"
    return lines


def make_cover(title: str, subtitle: str, art: list[bytes], accent: str | None = None) -> bytes:
    """Generate a 1200x1800 JPEG cover: tinted gradient, optional artwork collage, serif title."""
    W, H = 1200, 1800
    base = _hex_to_rgb(accent, (162, 74, 26))
    top = tuple(max(0, int(c * 0.35)) for c in base)
    bottom = tuple(min(255, int(c * 0.55 + 20)) for c in base)
    grad = Image.new("RGB", (1, 256))
    for y in range(256):
        t = y / 255
        grad.putpixel((0, y), tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)))
    img = grad.resize((W, H), Image.BICUBIC)

    tiles = [im for im in (open_image(b) for b in art[:9]) if im is not None]
    if tiles:
        n = len(tiles)
        cols = 3 if n >= 5 else (2 if n >= 2 else 1)
        rows = min(3, (n + cols - 1) // cols)
        tiles = tiles[: cols * rows]
        gap, margin = 24, 110
        size = min((W - 2 * margin - gap * (cols - 1)) // cols, 300)
        grid_w = cols * size + gap * (cols - 1)
        x0 = (W - grid_w) // 2
        y0 = 170
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        for idx in range(len(tiles)):
            r, c = divmod(idx, cols)
            x, y = x0 + c * (size + gap), y0 + r * (size + gap)
            sd.rounded_rectangle((x + 6, y + 14, x + size + 6, y + size + 14), radius=28, fill=(0, 0, 0, 110))
        shadow = shadow.filter(ImageFilter.GaussianBlur(14))
        img = Image.alpha_composite(img.convert("RGBA"), shadow)
        for idx, t in enumerate(tiles):
            r, c = divmod(idx, cols)
            x, y = x0 + c * (size + gap), y0 + r * (size + gap)
            t = ImageOps.fit(t.convert("RGBA"), (size, size), Image.LANCZOS)
            mask = Image.new("L", (size, size), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=28, fill=255)
            img.paste(t, (x, y), mask)
        img = img.convert("RGB")

    # soft dark band for the title
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for y in range(H // 2, H):
        a = int(150 * ((y - H // 2) / (H // 2)) ** 1.4)
        od.line([(0, y), (W, y)], fill=(10, 8, 6, a))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    d = ImageDraw.Draw(img)
    brand_font = _font(_FONT_CANDIDATES_BOLD, 34)
    d.text((W // 2, 92), "B L O O M S C R O L L", font=brand_font, fill=(255, 240, 225), anchor="mm")
    tf = _font(_FONT_CANDIDATES_BOLD, 104)
    lines = _wrap(d, title, tf, W - 200)
    if len(lines) > 3:
        tf = _font(_FONT_CANDIDATES_BOLD, 80)
        lines = _wrap(d, title, tf, W - 200)
    lh = int(tf.size * 1.15) if hasattr(tf, "size") else 110
    y = H - 330 - lh * len(lines)
    d.line([(W // 2 - 60, y - 50), (W // 2 + 60, y - 50)], fill=(255, 220, 190), width=4)
    for ln in lines:
        d.text((W // 2, y), ln, font=tf, fill=(255, 255, 255), anchor="ma")
        y += lh
    sf = _font(_FONT_CANDIDATES_REG, 46)
    d.text((W // 2, y + 50), subtitle, font=sf, fill=(255, 232, 214), anchor="ma")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88, optimize=True, progressive=True)
    return out.getvalue()


def _fmt_date(dt: datetime | None) -> str:
    if not dt:
        return ""
    return f"{dt.strftime('%B')} {dt.day}, {dt.year}"


def _xhtml_doc(title: str, body: str) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en" xml:lang="en">'
        f"<head><title>{html.escape(title)}</title>"
        '<link rel="stylesheet" type="text/css" href="style/book.css"/></head>'
        f"<body>{body}</body></html>"
    )


def build_epub(session, user: User, *, subscription_id=None, collection_id=None, kind=None, limit=200,
               title=None, tz=None) -> tuple[bytes, list[int]]:
    from ebooklib import epub

    rows = unread_items(session, user, subscription_id=subscription_id, collection_id=collection_id,
                        kind=kind, limit=limit)
    if not rows:
        return b"", []

    now = utcnow()
    # human dates (title, cover, metadata) in the reader's zone (default: server local time)
    today = datetime.now(tz) if tz is not None else datetime.now()
    book_title = (title or "").strip() or f"BloomScroll · {_fmt_date(today)}"

    # ---- group by feed (feeds ordered by subscription position/title; items oldest-first)
    groups: dict[int, dict] = {}
    for item, sub in rows:
        g = groups.setdefault(sub.id, {"sub": sub, "feed": item.feed, "items": []})
        g["items"].append(item)
    ordered = sorted(groups.values(), key=lambda g: (g["sub"].position or 0, sub_title(g["sub"], g["feed"]).lower()))
    for g in ordered:
        g["items"].sort(key=lambda i: (i.published_at or now, i.id))

    # ---- clean content + collect images
    prepared: list[tuple[dict, Item, BeautifulSoup, str | None]] = []
    wanted: list[str] = []
    for g in ordered:
        for it in g["items"]:
            soup = clean_html_soup(it.content_html or (f"<p>{html.escape(it.excerpt)}</p>" if it.excerpt else ""))
            srcs = [img["src"] for img in soup.find_all("img")]
            hero = None
            hero_cands = [s for s in ((f"/media/{it.image_path}" if it.image_path else None), it.image_remote_url) if s]
            if hero_cands and not any(h in srcs for h in hero_cands):
                hero = hero_cands[0]
            for s in ([hero] if hero else []) + srcs:
                if s not in wanted and (is_media_src(s) or is_remote_src(s)):
                    wanted.append(s)
            prepared.append((g, it, soup, hero))
    wanted = wanted[:MAX_IMAGES]
    raw_images = load_image_sources(wanted)

    book = epub.EpubBook()
    book.set_identifier(f"urn:uuid:{uuid.uuid4()}")
    book.set_title(book_title)
    book.set_language("en")
    book.add_author("BloomScroll")
    book.add_metadata("DC", "publisher", "BloomScroll")
    book.add_metadata("DC", "date", today.strftime("%Y-%m-%d"))
    book.add_metadata("DC", "description", f"{len(rows)} unread articles from {len(ordered)} feeds")

    css = epub.EpubItem(uid="style_book", file_name="style/book.css", media_type="text/css", content=BOOK_CSS)
    book.add_item(css)

    # images → epub items (converted where needed); src -> internal file name
    img_map: dict[str, str] = {}
    n = 0
    for src in wanted:
        raw = raw_images.get(src)
        if not raw:
            continue
        im = open_image(raw)
        if im is None:
            continue
        fmt = (im.format or "").upper()
        if fmt in ("JPEG", "PNG") and im.width <= 1600 and len(raw) <= 2_500_000:
            data, mime = raw, ("image/jpeg" if fmt == "JPEG" else "image/png")
        else:
            enc = encode_image(im, max_width=1600, fmt="auto", quality=82)
            if not enc:
                continue
            data, mime = enc
        n += 1
        ext = "jpg" if mime == "image/jpeg" else "png"
        fname = f"images/img{n:03d}.{ext}"
        book.add_item(epub.EpubItem(uid=f"img{n:03d}", file_name=fname, media_type=mime, content=data))
        img_map[src] = fname

    # cover
    art: list[bytes] = []
    for g in ordered:
        rel = sub_image_rel(g["sub"], g["feed"])
        if rel:
            b = read_media_file(rel)
            if b:
                art.append(b)
        if len(art) >= 9:
            break
    accent = next((sub_color(g["sub"], g["feed"]) for g in ordered if sub_color(g["sub"], g["feed"])), None)
    subtitle = f"{_fmt_date(today)} · {len(rows)} article{'s' if len(rows) != 1 else ''}"
    try:
        book.set_cover("images/cover.jpg", make_cover((title or "").strip() or "Unread Stories", subtitle, art, accent), create_page=True)
    except Exception:  # noqa: BLE001  pragma: no cover
        log.exception("cover generation failed")

    # title page
    feed_lis = "".join(
        f'<li><span class="count">{len(g["items"])}</span>{html.escape(sub_title(g["sub"], g["feed"]))}</li>'
        for g in ordered
    )
    title_body = (
        '<section class="titlepage" epub:type="titlepage">'
        '<p class="brand">BloomScroll</p>'
        f"<h1>{html.escape(book_title)}</h1>"
        f'<p class="meta">{html.escape(_fmt_date(today))} · {len(rows)} unread article{"s" if len(rows) != 1 else ""}'
        f" from {len(ordered)} feed{'s' if len(ordered) != 1 else ''}</p>"
        f'<ul class="feeds">{feed_lis}</ul></section>'
    )
    title_page = epub.EpubHtml(title="Title page", file_name="title.xhtml", lang="en")
    title_page.content = _xhtml_doc(book_title, title_body)
    title_page.add_item(css)
    book.add_item(title_page)

    toc = [epub.Link("title.xhtml", "Contents", "titlepage")]
    spine: list = (["cover"] if book.get_item_with_id("cover") else []) + [title_page, "nav"]
    by_group: dict[int, list] = {}
    group_pages: dict[int, epub.EpubHtml] = {}
    for gi, g in enumerate(ordered):
        ft = sub_title(g["sub"], g["feed"])
        sec = epub.EpubHtml(title=ft, file_name=f"feed_{gi + 1:03d}.xhtml", lang="en")
        cnt = len(g["items"])
        sec.content = _xhtml_doc(ft, f'<section class="feed-section" epub:type="part"><h1>{html.escape(ft)}</h1>'
                                     f"<p>{cnt} article{'s' if cnt != 1 else ''}</p></section>")
        sec.add_item(css)
        book.add_item(sec)
        group_pages[id(g)] = sec
        by_group[id(g)] = []

    item_ids: list[int] = []
    # spine must follow group order; build chapters group by group
    spine_tail: list = []
    for gi, g in enumerate(ordered):
        spine_tail.append(group_pages[id(g)])
        for (pg, it, soup, hero) in [p for p in prepared if p[0] is g]:
            for img in soup.find_all("img"):
                fname = img_map.get(img.get("src", ""))
                if fname:
                    img["src"] = fname
                    if not img.get("alt"):
                        img["alt"] = ""
                else:
                    img.decompose()
            content = to_xhtml_fragment(soup)
            ft = sub_title(g["sub"], g["feed"])
            it_title = (it.title or "").strip() or "Untitled"
            byline = " · ".join(html.escape(x) for x in (ft, (it.author or "").strip(), _fmt_date(it.published_at)) if x)
            hero_html = ""
            if hero and hero in img_map:
                hero_html = f'<figure class="hero"><img src="{img_map[hero]}" alt=""/></figure>'
            orig = ""
            if it.url and is_remote_src(it.url):
                orig = f'<p class="original">Read the original: <a href="{html.escape(it.url, quote=True)}">' \
                       f"{html.escape(urlparse(it.url).netloc)}</a></p>"
            if it.enclosure_url and is_remote_src(it.enclosure_url):
                orig += f'<p class="original">Episode audio: <a href="{html.escape(it.enclosure_url, quote=True)}">' \
                        f"download</a></p>"
            body = (
                '<article epub:type="chapter">'
                f'<header class="item-header"><p class="kicker">{html.escape(ft)}</p>'
                f"<h1>{html.escape(it_title)}</h1><p class=\"byline\">{byline}</p></header>"
                f'{hero_html}<div class="content">{content}</div>{orig}</article>'
            )
            ch = epub.EpubHtml(title=it_title, file_name=f"item_{it.id}.xhtml", lang="en")
            ch.content = _xhtml_doc(it_title, body)
            ch.add_item(css)
            book.add_item(ch)
            by_group[id(g)].append(ch)
            spine_tail.append(ch)
            item_ids.append(it.id)
        toc.append((epub.Section(sub_title(g["sub"], g["feed"]), group_pages[id(g)].file_name), by_group[id(g)]))

    book.toc = toc
    book.add_item(epub.EpubNcx())
    nav = epub.EpubNav()
    nav.add_item(css)
    book.add_item(nav)
    book.spine = spine + spine_tail

    buf = io.BytesIO()
    epub.write_epub(buf, book, {"epub3_pages": False})
    return buf.getvalue(), item_ids
