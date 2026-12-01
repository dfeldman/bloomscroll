"""HTML sanitisation for feed content.

Two passes:
  1. BeautifulSoup pre-pass: structural clean-up that needs context (absolutise URLs against
     the item's link, <picture> -> <img>, lazy-load attributes, tracking pixels, FeedBurner
     flare, unsafe iframes).
  2. nh3 (ammonia) with a strict allowlist as the final, authoritative sanitiser.
"""
from __future__ import annotations

import html as _html
import re
from urllib.parse import urljoin, urlparse

import nh3
from bs4 import BeautifulSoup, Comment

ALLOWED_TAGS = {
    "a", "abbr", "address", "article", "aside", "b", "bdi", "bdo", "blockquote", "br", "caption",
    "cite", "code", "col", "colgroup", "dd", "del", "details", "dfn", "div", "dl", "dt", "em",
    "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "i",
    "iframe", "img", "ins", "kbd", "li", "mark", "ol", "p", "pre", "q", "rp", "rt", "ruby", "s",
    "samp", "section", "small", "span", "strike", "strong", "sub", "summary", "sup", "table",
    "tbody", "td", "tfoot", "th", "thead", "time", "tr", "u", "ul", "var", "wbr", "audio", "video",
    "source",
}

ALLOWED_ATTRIBUTES: dict[str, set[str]] = {
    "a": {"href", "title"},
    "abbr": {"title"},
    "blockquote": {"cite"},
    "q": {"cite"},
    "del": {"cite", "datetime"},
    "ins": {"cite", "datetime"},
    "img": {"src", "alt", "title", "width", "height"},
    "iframe": {"src", "width", "height", "title", "allowfullscreen", "allow"},
    "td": {"colspan", "rowspan", "align"},
    "th": {"colspan", "rowspan", "align", "scope"},
    "col": {"span"},
    "colgroup": {"span"},
    "ol": {"start", "reversed", "type"},
    "li": {"value"},
    "time": {"datetime"},
    "audio": {"src", "controls", "preload"},
    "video": {"src", "controls", "preload", "poster", "width", "height"},
    "source": {"src", "type"},
}

URL_SCHEMES = {"http", "https", "mailto"}

# Hosts whose <img>s are analytics beacons, never content.
TRACKING_HOSTS = (
    "feeds.feedburner.com", "feedproxy.google.com", "pixel.wp.com", "stats.wordpress.com",
    "doubleclick.net", "google-analytics.com", "googletagmanager.com", "pixel.quantserve.com",
    "sb.scorecardresearch.com", "pi.feedsportal.com", "da.feedsportal.com", "rss.feedsportal.com",
    "feeds.wordpress.com", "ad.doubleclick.net", "pubads.g.doubleclick.net", "assoc-amazon.com",
    "tracking.feedpress.it", "feedpress.me/link", "mf.feeds.reuters.com", "res.feedsportal.com",
    "counter.theconversation.com", "analytics.", "pixel.", "beacon.", "track.", "tracker.",
)
TRACKING_PATH_RE = re.compile(r"(/~ff/|/~r/|/~a/|/pixel(\.|/|$)|/beacon(\.|/|$)|/1x1\.|/blank\.gif|/spacer\.gif|"
                              r"/transparent\.gif|/tracking(\.|/|$)|/open\.gif|/wf/open)", re.I)

EMBED_HOSTS = {
    "www.youtube.com", "youtube.com", "www.youtube-nocookie.com", "youtube-nocookie.com",
    "player.vimeo.com",
}

LAZY_SRC_ATTRS = ("data-src", "data-lazy-src", "data-original", "data-lazy", "data-url", "data-hi-res-src")

_WS_RE = re.compile(r"\s+")


def _abs(url: str | None, base_url: str | None) -> str | None:
    if not url:
        return url
    url = url.strip()
    if not url:
        return None
    low = url.lower()
    if low.startswith(("javascript:", "vbscript:", "data:")):
        return None
    if url.startswith("//"):
        scheme = urlparse(base_url).scheme if base_url else ""
        return f"{scheme or 'https'}:{url}"
    if base_url and not urlparse(url).scheme:
        try:
            return urljoin(base_url, url)
        except ValueError:
            return url
    return url


def _int_attr(val) -> int | None:
    if val is None:
        return None
    m = re.match(r"\s*(\d+)", str(val))
    return int(m.group(1)) if m else None


def _best_from_srcset(srcset: str | None) -> str | None:
    if not srcset:
        return None
    best, best_w = None, -1.0
    for part in srcset.split(","):
        bits = part.strip().split()
        if not bits:
            continue
        w = 1.0
        if len(bits) > 1:
            d = bits[1].lower()
            try:
                w = float(d[:-1]) if d[-1] in "wx" else 1.0
            except (ValueError, IndexError):
                w = 1.0
        if w > best_w:
            best, best_w = bits[0], w
    return best


def is_tracking_image(src: str | None, width=None, height=None) -> bool:
    w, h = _int_attr(width), _int_attr(height)
    if (w is not None and w <= 2) or (h is not None and h <= 2):
        return True
    if not src:
        return True
    try:
        p = urlparse(src)
    except ValueError:
        return True
    host = (p.netloc or "").lower()
    hostpath = host + p.path
    for t in TRACKING_HOSTS:
        if t.endswith("."):
            if host.startswith(t):
                return True
        elif t in hostpath:
            return True
    if TRACKING_PATH_RE.search(p.path or ""):
        return True
    return False


def _img_src(img) -> str | None:
    src = img.get("src")
    if not src or src.startswith("data:"):
        for attr in LAZY_SRC_ATTRS:
            if img.get(attr):
                return img.get(attr)
        cand = _best_from_srcset(img.get("data-srcset") or img.get("srcset"))
        if cand:
            return cand
        return None if (src or "").startswith("data:") else src
    return src


def _safe_embed(src: str | None) -> str | None:
    if not src:
        return None
    p = urlparse(src)
    if p.scheme not in ("http", "https"):
        return None
    host = p.netloc.lower()
    if host not in EMBED_HOSTS:
        return None
    if "youtube" in host and not p.path.startswith("/embed/"):
        return None
    if host == "player.vimeo.com" and not p.path.startswith("/video/"):
        return None
    return p._replace(scheme="https").geturl()


def _prepass(html: str, base_url: str | None) -> str:
    soup = BeautifulSoup(html, "html.parser")

    for c in soup.find_all(string=lambda t: isinstance(t, Comment)):
        c.extract()
    for t in soup.find_all(["script", "style", "noscript", "template", "form", "button", "input",
                            "select", "textarea", "object", "embed", "applet", "link", "meta", "svg",
                            "math", "canvas", "frame", "frameset"]):
        if t.name == "noscript":
            t.unwrap()  # often contains the real <img> for lazy-loaded images
        else:
            t.decompose()

    # FeedBurner / social share junk
    for t in soup.find_all(class_=re.compile(r"(feedflare|share-?buttons|sharedaddy|jp-relatedposts|wp-block-buttons)", re.I)):
        t.decompose()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if re.search(r"feeds\.feedburner\.com/~(ff|a)/|feedads\.g\.doubleclick\.net|feedsportal\.com/(c|r)/", href):
            a.decompose()

    # <picture> -> single <img>
    for pic in soup.find_all("picture"):
        img = pic.find("img")
        if img is None:
            src = None
            for source in pic.find_all("source"):
                src = _best_from_srcset(source.get("srcset")) or source.get("src")
                if src:
                    break
            if src:
                img = soup.new_tag("img", src=src)
        else:
            img = img.extract()
            if not _img_src(img):
                for source in pic.find_all("source"):
                    s = _best_from_srcset(source.get("srcset"))
                    if s:
                        img["src"] = s
                        break
        if img is not None:
            pic.replace_with(img)
        else:
            pic.decompose()

    for img in soup.find_all("img"):
        src = _abs(_img_src(img), base_url)
        if not src or is_tracking_image(src, img.get("width"), img.get("height")):
            parent = img.parent
            img.decompose()
            # remove links left empty by the removed pixel
            if parent is not None and parent.name == "a" and not parent.get_text(strip=True) and not parent.find("img"):
                parent.decompose()
            continue
        img["src"] = src

    for a in soup.find_all("a"):
        href = _abs(a.get("href"), base_url)
        if href:
            a["href"] = href
        else:
            a.unwrap()  # javascript:/empty links -> plain text

    for tag_name, attr in (("blockquote", "cite"), ("q", "cite"), ("video", "poster"), ("audio", "src"),
                           ("video", "src"), ("source", "src")):
        for t in soup.find_all(tag_name):
            if t.get(attr):
                v = _abs(t[attr], base_url)
                if v:
                    t[attr] = v
                else:
                    del t[attr]

    for f in soup.find_all("iframe"):
        src = _safe_embed(_abs(f.get("src") or f.get("data-src"), base_url))
        if not src:
            # leave a link to the embedded content instead of the frame, if any
            orig = _abs(f.get("src"), base_url)
            if orig and urlparse(orig).scheme in ("http", "https"):
                a = soup.new_tag("a", href=orig)
                a.string = "Embedded content"
                p = soup.new_tag("p")
                p.append(a)
                f.replace_with(p)
            else:
                f.decompose()
            continue
        f["src"] = src
    return str(soup)


def _attribute_filter(tag: str, attr: str, value: str) -> str | None:
    if tag == "iframe" and attr == "src":
        return _safe_embed(value)
    if attr in ("width", "height"):
        return value if re.fullmatch(r"\d{1,5}%?", value.strip()) else None
    return value


def sanitize_html(html: str | None, base_url: str | None = None) -> str:
    """nh3; absolutize src/href; strip scripts/styles/tracking pixels; lazy-load imgs;
    links rel=noopener target=_blank."""
    if not html or not html.strip():
        return ""
    try:
        pre = _prepass(html, base_url)
    except Exception:  # pragma: no cover - bs4 is very tolerant
        pre = html
    cleaned = nh3.clean(
        pre,
        tags=ALLOWED_TAGS,
        clean_content_tags={"script", "style"},
        attributes=ALLOWED_ATTRIBUTES,
        attribute_filter=_attribute_filter,
        url_schemes=URL_SCHEMES,
        link_rel="noopener noreferrer",
        strip_comments=True,
        set_tag_attribute_values={
            "a": {"target": "_blank"},
            "img": {"loading": "lazy", "decoding": "async"},
            "iframe": {"loading": "lazy", "referrerpolicy": "strict-origin-when-cross-origin",
                       "sandbox": "allow-scripts allow-same-origin allow-presentation allow-popups"},
        },
    )
    # Drop paragraphs/divs that ended up empty after removals
    cleaned = re.sub(r"<(p|div|span|figure)>\s*(<br>\s*)*</\1>", "", cleaned)
    return cleaned.strip()


def html_to_text(html: str | None) -> str:
    if not html:
        return ""
    if "<" not in html and "&" not in html:
        return _WS_RE.sub(" ", html).strip()
    try:
        soup = BeautifulSoup(html, "html.parser")
        for t in soup.find_all(["script", "style", "noscript", "template"]):
            t.decompose()
        for br in soup.find_all("br"):
            br.replace_with(" ")
        text = soup.get_text(" ")
    except Exception:  # pragma: no cover
        text = re.sub(r"<[^>]+>", " ", html)
    text = _html.unescape(text).replace(" ", " ")
    return _WS_RE.sub(" ", text).strip()


# Short blocks that are photo credits / captions rather than article text.
_CREDIT_RE = re.compile(
    r"^\s*(?:\|\s*)?(?:photo(?:graph)?s?|images?|illustrations?|pictures?|credits?|image\s+credit|"
    r"photo\s+credit|video|graphic|art)\s*(?:by\b|:|\u00a9)",
    re.I,
)
_CREDIT_CLASS_RE = re.compile(r"caption|credit|copyright|attribution", re.I)


def _excerpt_text(html: str | None) -> str:
    """Plain text for excerpts: like html_to_text but without figure captions / photo credits."""
    if not html or "<" not in html:
        return html_to_text(html)
    try:
        soup = BeautifulSoup(html, "html.parser")
        for t in soup.find_all(["script", "style", "noscript", "template", "figcaption", "caption"]):
            t.decompose()
        for t in soup.find_all(class_=_CREDIT_CLASS_RE):
            if not getattr(t, "decomposed", False):
                t.decompose()
        for t in soup.find_all(["p", "span", "small", "em", "i", "cite", "div"]):
            if getattr(t, "decomposed", False):
                continue
            txt = t.get_text(" ", strip=True)
            if txt and len(txt) <= 200 and _CREDIT_RE.match(txt):
                t.decompose()
        text = html_to_text(str(soup))
    except Exception:  # pragma: no cover
        return html_to_text(html)
    return text or html_to_text(html)  # caption-only posts: keep the caption rather than nothing


def make_excerpt(html: str | None, max_len: int = 320) -> str:
    text = _excerpt_text(html)
    if len(text) <= max_len:
        return text
    limit = max(1, max_len - 1)  # room for the ellipsis
    cut = text[:limit]
    sp = cut.rfind(" ")
    if sp >= int(limit * 0.6):
        cut = cut[:sp]
    cut = cut.rstrip(" ,;:.-–—([{\"'")
    return cut + "…"


def word_count(text: str) -> int:
    return len(re.findall(r"\w+", text or ""))
