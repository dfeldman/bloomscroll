from test_fetch_helpers import fixture_bytes, web  # noqa: F401

from app.services.discovery import discover_feeds, normalize_url


def test_normalize_url():
    assert normalize_url("example.com") == "https://example.com/"
    assert normalize_url("feed://example.com/rss") == "http://example.com/rss"
    assert normalize_url("HTTPS://Example.COM:443/a#frag") == "https://example.com/a"


def test_discover_direct_feed(web):
    web.feed("https://comics.example.org/atom.xml", "atom10.xml")
    res = discover_feeds("https://comics.example.org/atom.xml")
    assert res == [{"url": "https://comics.example.org/atom.xml", "title": "Comic Strips Weekly",
                    "kind": "article", "format": "atom10"}]


def test_discover_from_html_alternates(web):
    web.route("https://tech.example.com/", fixture_bytes("site.html"), content_type="text/html")
    web.feed("https://tech.example.com/feed/", "rss20_articles.xml")
    web.feed("https://tech.example.com/comments/atom.xml", "atom10.xml")
    res = discover_feeds("tech.example.com")
    urls = [r["url"] for r in res]
    assert urls == ["https://tech.example.com/feed/", "https://tech.example.com/comments/atom.xml"]
    assert res[0]["format"] == "rss20" and res[0]["title"] == "Example Tech Daily"


def test_discover_podcast_kind(web):
    web.feed("https://pod.example.com/feed.xml", "podcast_itunes.xml")
    res = discover_feeds("https://pod.example.com/feed.xml")
    assert res[0]["kind"] == "podcast"


def test_discover_common_paths(web):
    web.route("https://plain.example/", b"<html><head><title>x</title></head><body>hi</body></html>",
              content_type="text/html")
    web.feed("https://plain.example/index.xml", "rss10_rdf.xml")
    res = discover_feeds("https://plain.example/")
    assert len(res) == 1 and res[0]["url"] == "https://plain.example/index.xml"
    assert res[0]["format"] == "rss10"


def test_discover_nothing(web):
    web.route("https://nofeed.example/", b"<html><body>nothing</body></html>", content_type="text/html")
    assert discover_feeds("https://nofeed.example/") == []
