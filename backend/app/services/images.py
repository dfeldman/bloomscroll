"""Remote image caching (WebP thumbnails + dominant colour)."""
from __future__ import annotations

import colorsys
import hashlib
import io
import logging
import os
import uuid
from dataclasses import dataclass
from pathlib import Path

import requests
from PIL import Image, ImageOps, UnidentifiedImageError

from ..config import Config

log = logging.getLogger(__name__)

MAX_DOWNLOAD_BYTES = 15 * 1024 * 1024
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
KINDS = {"feeds", "items", "favicons", "custom"}
# Default max dimension per kind (used when the caller passes the generic default)
KIND_SIZES = {"feeds": 600, "items": 1000, "favicons": 64, "custom": 800}
Image.MAX_IMAGE_PIXELS = 60_000_000  # decompression-bomb guard


@dataclass
class CachedImage:
    path: str  # relative to MEDIA_DIR
    color: str | None


def media_dir() -> Path:
    try:
        from flask import current_app

        return Path(current_app.config["MEDIA_DIR"])
    except RuntimeError:
        return Path(Config.MEDIA_DIR)
    except Exception:  # pragma: no cover
        return Path(Config.MEDIA_DIR)


def _rel_path(kind: str, key: str) -> str:
    h = hashlib.sha1(key.encode("utf-8", "replace")).hexdigest()
    return f"{kind}/{h[:2]}/{h}.webp"


# ---------------------------------------------------------------- colour


def dominant_color(img: Image.Image) -> str | None:
    """A pleasant dominant colour as #rrggbb: ignores near-white/black/grey pixels where
    possible, picks the most populated hue bucket, and slightly saturates it."""
    try:
        im = img.copy()
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGBA", im.size, (255, 255, 255, 0))
            bg.alpha_composite(im)
            im = bg
        im.thumbnail((64, 64))
        rgba = im.convert("RGBA")
        raw = rgba.tobytes()
        pixels = [tuple(raw[i:i + 4]) for i in range(0, len(raw), 4) if raw[i + 3] >= 128]
        if not pixels:
            return None
        buckets: dict[tuple[int, int, int], list] = {}
        fallback: list = []
        for r, g, b, _a in pixels:
            h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            fallback.append((r, g, b))
            if l > 0.92 or l < 0.08 or s < 0.12:
                continue
            key = (int(h * 18) % 18, min(int(l * 4), 3), min(int(s * 3), 2))
            entry = buckets.setdefault(key, [0, 0, 0, 0, 0.0])
            entry[0] += r
            entry[1] += g
            entry[2] += b
            entry[3] += 1
            entry[4] += 0.5 + s  # favour more colourful pixels
        if buckets and sum(e[3] for e in buckets.values()) >= max(8, len(pixels) * 0.03):
            best = max(buckets.values(), key=lambda e: e[4])
            n = best[3]
            r, g, b = best[0] / n, best[1] / n, best[2] / n
        else:
            n = len(fallback)
            r = sum(p[0] for p in fallback) / n
            g = sum(p[1] for p in fallback) / n
            b = sum(p[2] for p in fallback) / n
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        if s > 0.05:
            s = min(1.0, s * 1.15 + 0.05)
        # keep it usable as a tint: avoid extremes
        l = min(max(l, 0.18), 0.78)
        r, g, b = colorsys.hls_to_rgb(h, l, s)
        return "#{:02x}{:02x}{:02x}".format(round(r * 255), round(g * 255), round(b * 255))
    except Exception:  # pragma: no cover
        log.debug("dominant colour failed", exc_info=True)
        return None


# ---------------------------------------------------------------- processing


def _process(data: bytes, max_size: int, kind: str) -> Image.Image:
    """Decode, orient, flatten and resize. Raises on undecodable data."""
    im = Image.open(io.BytesIO(data))
    if getattr(im, "is_animated", False):
        im.seek(0)
    im.load()
    try:
        im = ImageOps.exif_transpose(im)
    except Exception:
        pass
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA" if ("transparency" in im.info or im.mode in ("LA", "PA", "P")) else "RGB")
    if kind == "items":
        # wide hero images: bound the width, and keep height sane for very tall images
        if im.width > max_size or im.height > max_size * 2:
            im.thumbnail((max_size, max_size * 2), Image.LANCZOS)
    else:
        if im.width > max_size or im.height > max_size:
            im.thumbnail((max_size, max_size), Image.LANCZOS)
    return im


def _save_webp(im: Image.Image, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.{uuid.uuid4().hex}.tmp")
    try:
        im.save(tmp, "WEBP", quality=82, method=4)
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _download(url: str) -> bytes | None:
    headers = {"User-Agent": Config.USER_AGENT, "Accept": "image/avif,image/webp,image/*,*/*;q=0.5"}
    resp = requests.get(url, headers=headers, timeout=(5, 15), stream=True, allow_redirects=True)
    try:
        if resp.status_code != 200:
            return None
        ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype and not (ctype.startswith("image/") or ctype in ("application/octet-stream", "binary/octet-stream")):
            return None
        if ctype == "image/svg+xml":
            return None
        clen = resp.headers.get("Content-Length")
        if clen and clen.isdigit() and int(clen) > MAX_DOWNLOAD_BYTES:
            return None
        buf = io.BytesIO()
        for chunk in resp.iter_content(64 * 1024):
            if not chunk:
                continue
            buf.write(chunk)
            if buf.tell() > MAX_DOWNLOAD_BYTES:
                return None
        return buf.getvalue()
    finally:
        try:
            resp.close()
        except Exception:
            pass


def cache_remote_image(url: str, kind: str, max_size: int = 800) -> CachedImage | None:
    """Download and cache an image as WebP under MEDIA_DIR/<kind>/<sha1[:2]>/<sha1>.webp.
    Dedupes by URL hash (an existing file is reused). Never raises."""
    try:
        if not url or kind not in KINDS:
            return None
        if not url.lower().startswith(("http://", "https://")):
            return None
        if max_size == 800 and kind in KIND_SIZES:
            max_size = KIND_SIZES[kind]
        rel = _rel_path(kind, url)
        dest = media_dir() / rel
        if dest.exists() and dest.stat().st_size > 0:
            try:
                with Image.open(dest) as im:
                    return CachedImage(path=rel, color=dominant_color(im))
            except Exception:
                try:
                    dest.unlink()
                except OSError:
                    pass
        data = _download(url)
        if not data:
            return None
        try:
            im = _process(data, max_size, kind)
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
            return None
        if kind != "favicons" and (im.width < 16 or im.height < 16):
            return None  # tracking pixels / spacers
        color = dominant_color(im)
        _save_webp(im, dest)
        return CachedImage(path=rel, color=color)
    except Exception:
        log.info("image cache failed for %s", url, exc_info=True)
        return None


def save_uploaded_image(file_storage) -> CachedImage:
    """Store a user-uploaded artwork under 'custom/'. Raises ValueError if invalid."""
    if file_storage is None:
        raise ValueError("No file uploaded")
    try:
        data = file_storage.read(MAX_UPLOAD_BYTES + 1)
    except Exception as exc:
        raise ValueError("Could not read upload") from exc
    if not data:
        raise ValueError("Empty file")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("Image too large")
    try:
        im = _process(data, KIND_SIZES["custom"], "custom")
    except Exception as exc:
        raise ValueError("Not a valid image (png, jpg, webp or gif expected)") from exc
    # unique per upload so deleting one subscription's artwork never affects another's
    key = hashlib.sha1(data).hexdigest() + uuid.uuid4().hex
    rel = _rel_path("custom", key)
    dest = media_dir() / rel
    color = dominant_color(im)
    _save_webp(im, dest)
    return CachedImage(path=rel, color=color)


def delete_media(rel_path: str | None) -> None:
    if not rel_path:
        return
    try:
        root = media_dir().resolve()
        target = (root / rel_path).resolve()
        target.relative_to(root)  # raises if outside MEDIA_DIR
        if target.is_file():
            target.unlink()
    except (ValueError, OSError):
        return
