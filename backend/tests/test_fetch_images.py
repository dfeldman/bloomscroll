import io

import pytest
from PIL import Image
from test_fetch_helpers import ctx, png_bytes, web  # noqa: F401

from app.services import images


def test_cache_remote_image_webp_and_color(app, web):
    web.image("https://img.example/a.png", png_bytes((30, 90, 200), (2000, 1000)))
    with app.app_context():
        c = images.cache_remote_image("https://img.example/a.png", "items", 1000)
        assert c is not None
        assert c.path.startswith("items/") and c.path.endswith(".webp")
        f = images.media_dir() / c.path
        assert f.exists() and str(f).startswith(str(app.config["MEDIA_DIR"]))
        with Image.open(f) as im:
            assert im.format == "WEBP"
            assert im.width == 1000
        r, g, b = (int(c.color[i:i + 2], 16) for i in (1, 3, 5))
        assert b > r and b > g  # blue-ish
        # dedupe: second call reuses the file, no extra download
        n = len(web.calls)
        c2 = images.cache_remote_image("https://img.example/a.png", "items", 1000)
        assert c2.path == c.path and c2.color  # colour recomputed from the cached webp
        assert len(web.calls) == n


def test_feed_artwork_resized_square(app, web):
    web.image("https://img.example/art.png", png_bytes((10, 160, 60), (1400, 1400)))
    with app.app_context():
        c = images.cache_remote_image("https://img.example/art.png", "feeds", 600)
        with Image.open(images.media_dir() / c.path) as im:
            assert im.size == (600, 600)


def test_dominant_color_ignores_white_background():
    im = Image.new("RGB", (100, 100), (255, 255, 255))
    for x in range(30, 70):
        for y in range(30, 70):
            im.putpixel((x, y), (220, 30, 30))
    col = images.dominant_color(im)
    r, g, b = (int(col[i:i + 2], 16) for i in (1, 3, 5))
    assert r > 150 and g < 90 and b < 90


@pytest.mark.parametrize("body,ctype", [
    (b"<html>not an image</html>", "text/html"),
    (b"garbage-bytes-not-png", "image/png"),
])
def test_cache_remote_image_rejects_bad(app, web, body, ctype):
    web.route("https://img.example/bad", body, content_type=ctype)
    with app.app_context():
        assert images.cache_remote_image("https://img.example/bad", "items") is None


def test_cache_remote_image_never_raises(app, web, monkeypatch):
    import requests

    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(requests, "get", boom)
    with app.app_context():
        assert images.cache_remote_image("https://img.example/x.png", "items") is None
        assert images.cache_remote_image("https://img.example/x.png", "../etc") is None
        assert images.cache_remote_image("file:///etc/passwd", "items") is None


def test_tiny_images_skipped(app, web):
    web.image("https://img.example/pixel.png", png_bytes(size=(1, 1)))
    with app.app_context():
        assert images.cache_remote_image("https://img.example/pixel.png", "items") is None


class _Upload:
    def __init__(self, data):
        self.stream = io.BytesIO(data)

    def read(self, n=-1):
        return self.stream.read(n)


def test_save_uploaded_image_and_delete(app):
    with app.app_context():
        c = images.save_uploaded_image(_Upload(png_bytes((250, 200, 0), (300, 300))))
        assert c.path.startswith("custom/")
        f = images.media_dir() / c.path
        assert f.exists()
        images.delete_media(c.path)
        assert not f.exists()
        with pytest.raises(ValueError):
            images.save_uploaded_image(_Upload(b"not an image"))
        # path traversal is ignored
        outside = app.config["DATA_DIR"] / "keep.txt"
        outside.write_text("x")
        images.delete_media("../keep.txt")
        assert outside.exists()
        images.delete_media(None)
