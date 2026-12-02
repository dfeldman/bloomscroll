import time
from datetime import timedelta

import pytest
from sqlalchemy import select
from test_fetch_helpers import ctx, fixture_bytes, png_bytes, web  # noqa: F401

from app.models import ExpiredGuid, Feed, Item, ItemTag, Tag, utcnow
from app.services import fetcher
from app.services.fetcher import FetchError, ensure_feed, parse_duration, refresh_feed
from app.settings import update_system_settings

RSS = "https://tech.example.com/feed/"
ATOM = "https://comics.example.org/atom.xml"
RDF = "https://science.example.net/rss"
POD = "https://pod.example.com/feed.xml"


def items_of(s, feed):
    return {i.guid: i for i in s.execute(select(Item).where(Item.feed_id == feed.id)).scalars()}


def tags_of(s, item):
    return sorted(s.execute(select(Tag.name).join(ItemTag).where(ItemTag.item_id == item.id)).scalars())


@pytest.mark.parametrize("value,expected", [
    ("1:02:03", 3723), ("62:03", 3723), ("3723", 3723), ("3723.4", 3723), ("01:02:03", 3723),
    ("45", 45), ("1h 2m 3s", 3723), ("", None), (None, None), ("abc", None), ("0", None), ("1:2:3:4", None),
])
def test_parse_duration(value, expected):
    assert parse_duration(value) == expected


def test_rss20_articles(ctx, web):
    web.feed(RSS, "rss20_articles.xml")
    web.image("https://cdn.example.com/thumbs/rocket.jpg", png_bytes((40, 120, 220), (640, 360)))
    web.image("https://tech.example.com/logo.png", png_bytes((220, 80, 10), (300, 300)))
    feed = ensure_feed(ctx, RSS)
    assert feed.id and feed.title == "Example Tech Daily"
    assert feed.format == "rss20" and feed.kind == "article"
    assert feed.site_url == "https://tech.example.com/"
    assert feed.description == "News about technology and science."
    assert feed.language == "en-us"
    assert feed.last_error is None and feed.error_count == 0 and feed.last_success_at
    assert feed.next_fetch_at > utcnow() + timedelta(minutes=55)
    assert feed.image_path and feed.image_path.startswith("feeds/") and feed.image_color

    items = items_of(ctx, feed)
    assert set(items) == {"tech-example-1001", "https://tech.example.com/2026/11/chips",
                          "https://tech.example.com/2026/11/no-guid"}
    a = items["tech-example-1001"]
    assert a.title == "Rocket lands on barge, again"
    assert a.author == "Sam Writer"
    assert a.url == "https://tech.example.com/2026/11/rocket-lands"
    # content:encoded preferred over description, sanitized, relative urls against item link
    assert "booster touched down" in a.content_html
    assert "<script" not in a.content_html and "alert" not in a.content_html
    assert 'href="https://tech.example.com/2026/11/details"' in a.content_html
    assert 'src="https://tech.example.com/images/booster.jpg"' in a.content_html
    assert "pixel.gif" not in a.content_html and "feedburner" not in a.content_html
    assert a.word_count > 10 and a.excerpt.startswith("The booster touched down")
    # published converted to naive UTC (+0100 -> 13:30)
    assert a.published_at.hour == 13 and a.published_at.tzinfo is None
    # image priority: media:thumbnail first; cached (deferred to the fetch pool for new feeds)
    deadline = time.time() + 5
    while fetcher.inflight_feed_ids() and time.time() < deadline:
        time.sleep(0.02)
    ctx.expire_all()
    items = items_of(ctx, feed)
    a = items["tech-example-1001"]
    assert a.image_remote_url == "https://cdn.example.com/thumbs/rocket.jpg"
    assert a.image_path and a.image_path.startswith("items/") and a.image_color
    assert tags_of(ctx, a) == ["rockets-&-launches", "space"]
    b = items["https://tech.example.com/2026/11/chips"]
    assert b.image_remote_url == "https://cdn.example.com/media/chip.jpg"  # media:content image
    assert b.image_path is None  # 404 -> not cached, no crash
    c = items["https://tech.example.com/2026/11/no-guid"]
    assert c.image_remote_url == "https://cdn.example.com/media/photo.png"  # image enclosure
    assert c.enclosure_url is None  # image enclosures are not media enclosures
    assert c.content_html == "Plain text description only."


def test_atom10(ctx, web):
    web.feed(ATOM, "atom10.xml")
    feed = ensure_feed(ctx, ATOM)
    assert feed.format == "atom10" and feed.author == "Randall Artist"
    items = items_of(ctx, feed)
    g = items["https://comics.example.org/3001/"]
    assert "<strong>content</strong>" in g.content_html  # content preferred over summary
    assert 'src="https://comics.example.org/comics/gravity_wells.png"' in g.content_html
    assert g.image_remote_url == "https://comics.example.org/comics/gravity_wells.png"  # first <img>
    assert tags_of(ctx, g) == ["physics", "space"]
    fish = items["https://comics.example.org/3000/"]
    assert fish.title == "Fish & Chips"
    assert fish.published_at.hour == 17  # -05:00 -> UTC
    future = items["tag:comics.example.org,2026:9999"]
    assert future.published_at <= utcnow()  # clamped
    assert "Time travel" in future.content_html


def test_rss10_rdf(ctx, web):
    web.feed(RDF, "rss10_rdf.xml")
    feed = ensure_feed(ctx, RDF)
    assert feed.format == "rss10" and feed.title == "Science Notes (RDF)"
    items = items_of(ctx, feed)
    assert len(items) == 2
    o = items["https://science.example.net/a1"]
    assert o.author == "Dr. Ink" and o.excerpt == "Octopuses may dream, researchers say."
    assert tags_of(ctx, o) == ["biology"]


def test_podcast(ctx, web):
    web.feed(POD, "podcast_itunes.xml")
    web.image("https://pod.example.com/art/show-3000.jpg", png_bytes((120, 20, 160), (1200, 1200)))
    feed = ensure_feed(ctx, POD)
    assert feed.kind == "podcast"
    assert feed.author == "Curious Media"
    # itunes:image wins over channel <image>
    assert feed.image_remote_url == "https://pod.example.com/art/show-3000.jpg"
    assert feed.image_path
    items = items_of(ctx, feed)
    e12, e11, e10 = items["curious-ep-12"], items["curious-ep-11"], items["curious-ep-10"]
    assert e12.enclosure_url == "https://cdn.pod.example.com/ep12.mp3"
    assert e12.enclosure_type == "audio/mpeg" and e12.enclosure_length == 45678901
    assert (e12.duration_seconds, e11.duration_seconds, e10.duration_seconds) == (3723, 3723, 3723)
    assert e12.episode_number == 12 and e12.season_number == 2 and e10.episode_number is None
    assert e12.image_remote_url == "https://pod.example.com/art/ep12.jpg"  # episode itunes:image
    assert "Show notes" in e12.content_html


def test_upsert_dedupe_and_update(ctx, web):
    web.feed(RSS, "rss20_articles.xml")
    feed = ensure_feed(ctx, RSS)
    assert len(items_of(ctx, feed)) == 3
    r = refresh_feed(ctx, feed, force=True)
    assert r.new_items == 0 and r.error is None
    assert len(items_of(ctx, feed)) == 3
    body = fixture_bytes("rss20_articles.xml").replace(b"Rocket lands on barge, again", b"Rocket lands (updated)")
    web.route(RSS, body, content_type="application/rss+xml")
    r = refresh_feed(ctx, feed, force=True)
    assert r.new_items == 0
    assert items_of(ctx, feed)["tech-example-1001"].title == "Rocket lands (updated)"


def test_ensure_feed_reuses_existing(ctx, web):
    web.feed(RSS, "rss20_articles.xml")
    f1 = ensure_feed(ctx, RSS)
    deadline = time.time() + 5  # let the deferred image caching (fetch pool) finish
    while fetcher.inflight_feed_ids() and time.time() < deadline:
        time.sleep(0.02)
    n = len(web.calls)
    f2 = ensure_feed(ctx, "tech.example.com/feed/")
    assert f1.id == f2.id and len(web.calls) == n


def test_ensure_feed_from_html_page(ctx, web):
    web.route("https://tech.example.com/", fixture_bytes("site.html"), content_type="text/html")
    web.feed(RSS, "rss20_articles.xml")
    feed = ensure_feed(ctx, "https://tech.example.com/")
    assert feed.url == RSS and feed.title == "Example Tech Daily"


def test_ensure_feed_failure_leaves_no_row(ctx, web):
    web.route("https://nofeed.example/", b"<html><body>no feeds</body></html>", content_type="text/html")
    with pytest.raises(FetchError):
        ensure_feed(ctx, "https://nofeed.example/")
    web.route("https://broken.example/feed", b"<rss><channel><title>x", status=500)
    with pytest.raises(FetchError):
        ensure_feed(ctx, "https://broken.example/feed")
    ctx.commit()
    assert ctx.query(Feed).count() == 0


def test_ensure_feed_no_fetch(ctx, web):
    feed = ensure_feed(ctx, "https://later.example/rss", fetch=False, title="Later")
    assert feed.id and feed.title == "Later" and feed.next_fetch_at is not None
    assert web.calls == []


def test_conditional_get_304(ctx, web):
    seen = []

    def handler(url, headers):
        from test_fetch_helpers import FakeResponse

        seen.append(dict(headers))
        if headers.get("If-None-Match") == '"v1"':
            return FakeResponse(url, 304, b"", {})
        return FakeResponse(url, 200, fixture_bytes("rss10_rdf.xml"),
                            {"Content-Type": "application/rdf+xml", "ETag": '"v1"',
                             "Last-Modified": "Sat, 28 Nov 2026 10:00:00 GMT"})

    web.route(RDF, handler)
    feed = ensure_feed(ctx, RDF)
    assert feed.etag == '"v1"' and feed.last_modified.startswith("Sat")
    feed.error_count = 2
    feed.last_error = "old"
    r = refresh_feed(ctx, feed)
    assert r.new_items == 0 and r.error is None
    assert seen[-1]["If-None-Match"] == '"v1"'
    assert seen[-1]["If-Modified-Since"] == "Sat, 28 Nov 2026 10:00:00 GMT"
    assert feed.error_count == 0 and feed.last_error is None
    assert len(items_of(ctx, feed)) == 2
    # force skips conditional headers
    refresh_feed(ctx, feed, force=True)
    assert "If-None-Match" not in seen[-1]


def test_errors_backoff_and_reset(ctx, web):
    web.feed(RDF, "rss10_rdf.xml")
    feed = ensure_feed(ctx, RDF)
    web.route(RDF, b"oops", status=503)
    r1 = refresh_feed(ctx, feed, force=True)
    assert r1.error and "503" in r1.error
    assert feed.error_count == 1 and "503" in feed.last_error
    d1 = feed.next_fetch_at - feed.last_fetched_at
    refresh_feed(ctx, feed, force=True)
    refresh_feed(ctx, feed, force=True)
    assert feed.error_count == 3
    d3 = feed.next_fetch_at - feed.last_fetched_at
    assert d3 == d1 * 4
    for _ in range(10):
        refresh_feed(ctx, feed, force=True)
    assert feed.next_fetch_at - feed.last_fetched_at == timedelta(hours=24)  # capped
    # not a feed
    web.route(RDF, b"<html><body>moved</body></html>", content_type="text/html")
    r = refresh_feed(ctx, feed, force=True)
    assert "web page" in r.error
    # recovery resets
    web.feed(RDF, "rss10_rdf.xml")
    r = refresh_feed(ctx, feed, force=True)
    assert r.error is None and feed.error_count == 0 and feed.last_error is None


def test_connection_error_recorded(ctx, web):
    import requests

    web.feed(RDF, "rss10_rdf.xml")
    feed = ensure_feed(ctx, RDF)
    web.route(RDF, requests.ConnectionError("refused"))
    r = refresh_feed(ctx, feed, force=True)
    assert r.error == "Could not connect to the server" and feed.error_count == 1


def _dated_rss(n_items, start_days_ago, step_days=1):
    from email.utils import format_datetime
    from datetime import timezone

    now = utcnow().replace(tzinfo=timezone.utc)
    parts = []
    for i in range(n_items):
        d = now - timedelta(days=start_days_ago + i * step_days)
        parts.append(f"<item><title>Item {i}</title><guid isPermaLink='false'>urn:g{i}</guid><link>https://d.example/{i}</link>"
                     f"<pubDate>{format_datetime(d)}</pubDate><description>Text {i}</description></item>")
    return ("<?xml version='1.0'?><rss version='2.0'><channel><title>Dated</title>"
            "<link>https://d.example/</link>" + "".join(parts) + "</channel></rss>").encode()


def test_retention_skip_and_tombstones(ctx, web):
    update_system_settings(ctx, {"retention_days": 30, "min_items_per_feed": 2})
    ctx.commit()
    url = "https://d.example/rss"
    # items 0..5 at 40,41,.. days old -> all older than cutoff; newest 2 exempt via min_items
    web.route(url, _dated_rss(6, 40), content_type="application/rss+xml")
    feed = ensure_feed(ctx, url)
    assert set(items_of(ctx, feed)) == {"urn:g0", "urn:g1"}

    # fresh items are imported; tombstoned guid is skipped
    web.route(url, _dated_rss(5, 1), content_type="application/rss+xml")
    ctx.add(ExpiredGuid(feed_id=feed.id, guid="urn:g3"))
    ctx.commit()
    r = refresh_feed(ctx, feed, force=True)
    assert set(items_of(ctx, feed)) == {"urn:g0", "urn:g1", "urn:g2", "urn:g4"}
    assert r.new_items == 2  # g0/g1 already existed (updated), g3 tombstoned

def test_retention_per_feed_never(ctx, web):
    update_system_settings(ctx, {"retention_days": 30, "min_items_per_feed": 0})
    ctx.commit()
    url = "https://d.example/rss"
    web.route(url, _dated_rss(4, 100), content_type="application/rss+xml")
    feed = ensure_feed(ctx, url, fetch=False)
    feed.retention_days = 0
    refresh_feed(ctx, feed)
    assert len(items_of(ctx, feed)) == 4


def test_ai_hook_called_with_new_ids(ctx, web, monkeypatch):
    from app.services import ai

    calls = []
    monkeypatch.setattr(ai, "on_new_items", lambda ids: calls.append(list(ids)))
    web.feed(RDF, "rss10_rdf.xml")
    feed = ensure_feed(ctx, RDF)
    assert len(calls) == 1 and len(calls[0]) == 2
    refresh_feed(ctx, feed, force=True)
    assert len(calls) == 1  # no new items -> not called again


def test_ai_hook_failure_is_ignored(ctx, web, monkeypatch):
    from app.services import ai

    def boom(ids):
        raise RuntimeError("ai down")

    monkeypatch.setattr(ai, "on_new_items", boom)
    web.feed(RDF, "rss10_rdf.xml")
    feed = ensure_feed(ctx, RDF)
    assert feed.last_error is None


def test_refresh_feeds_async(app, ctx, web):
    web.feed(RDF, "rss10_rdf.xml")
    web.feed(ATOM, "atom10.xml")
    f1 = ensure_feed(ctx, RDF, fetch=False)
    f2 = ensure_feed(ctx, ATOM, fetch=False)
    ctx.commit()
    ids = [f1.id, f2.id]
    assert fetcher.refresh_feeds_async([]) == 0
    queued = fetcher.refresh_feeds_async(ids)
    assert queued == 2
    deadline = time.time() + 15
    while fetcher.inflight_feed_ids() and time.time() < deadline:
        time.sleep(0.05)
    assert not fetcher.inflight_feed_ids()
    ctx.expire_all()
    assert ctx.query(Item).count() == 5
    assert ctx.get(Feed, f1.id).last_success_at is not None


def test_refresh_feeds_async_dedupes_inflight(app, ctx, web):
    import threading

    gate = threading.Event()

    def slow(url, headers):
        from test_fetch_helpers import FakeResponse

        gate.wait(5)
        return FakeResponse(url, 200, fixture_bytes("rss10_rdf.xml"), {"Content-Type": "application/xml"})

    web.route(RDF, slow)
    f = ensure_feed(ctx, RDF, fetch=False)
    ctx.commit()
    assert fetcher.refresh_feeds_async([f.id]) == 1
    assert fetcher.refresh_feeds_async([f.id]) == 0  # already in flight
    gate.set()
    deadline = time.time() + 10
    while fetcher.inflight_feed_ids() and time.time() < deadline:
        time.sleep(0.05)
    assert not fetcher.inflight_feed_ids()


def test_scheduler_status_and_due_feeds(app, ctx, web):
    from app.services import scheduler

    st = scheduler.scheduler_status()
    assert set(st) == {"running", "last_refresh_at", "last_expiry_at", "next_refresh_at"}
    assert st["running"] is False and st["next_refresh_at"] is None

    web.feed(RDF, "rss10_rdf.xml")
    due = ensure_feed(ctx, RDF, fetch=False)
    later = ensure_feed(ctx, ATOM, fetch=False)
    later.next_fetch_at = utcnow() + timedelta(hours=1)
    ctx.commit()
    assert scheduler.refresh_due_feeds() == 1
    deadline = time.time() + 10
    while fetcher.inflight_feed_ids() and time.time() < deadline:
        time.sleep(0.05)
    assert ATOM not in web.urls()
    assert scheduler.scheduler_status()["last_refresh_at"] is not None
    assert scheduler.run_expiry() == 0
    assert scheduler.scheduler_status()["last_expiry_at"] is not None


def test_start_scheduler_runs(app):
    from app.services import scheduler

    try:
        scheduler.start_scheduler(app)
        scheduler.start_scheduler(app)  # idempotent
        st = scheduler.scheduler_status()
        assert st["running"] is True and st["next_refresh_at"] is not None
        assert st["next_refresh_at"].tzinfo is None
    finally:
        scheduler.stop_scheduler()
    assert scheduler.scheduler_status()["running"] is False


def test_guids_stable_across_redirect_changes(ctx, web):
    from test_fetch_helpers import FakeResponse

    body = (b"<?xml version='1.0'?><rss version='2.0'><channel><title>R</title><link>http://r.example/</link>"
            b"<item><title>A</title><guid>/posts/a</guid></item><item><title>B</title><guid>/posts/b</guid></item>"
            b"</channel></rss>")
    final = {"url": "https://r.example/feed"}  # first fetch: redirected to https
    web.route("http://r.example/feed", lambda url, h: FakeResponse(final["url"], 200, body,
                                                                  {"Content-Type": "application/rss+xml"}))
    feed = ensure_feed(ctx, "http://r.example/feed")
    assert len(items_of(ctx, feed)) == 2
    final["url"] = "http://r.example/feed"  # redirect removed
    fetcher._content_hashes.clear()
    r = refresh_feed(ctx, feed, force=True)
    assert r.new_items == 0 and len(items_of(ctx, feed)) == 2


def test_ensure_feed_redirect_to_https_dedupes(ctx, web):
    """Regression: http://x/feed (redirecting to https) and https://x/feed became two Feeds."""
    from test_fetch_helpers import FakeResponse

    body = fixture_bytes("rss20_articles.xml")
    web.feed(RSS, "rss20_articles.xml")
    https_feed = ensure_feed(ctx, RSS)
    http_url = RSS.replace("https://", "http://")
    web.route(http_url, lambda url, h: FakeResponse(RSS, 200, body, {"Content-Type": "application/rss+xml"}))
    assert ensure_feed(ctx, http_url).id == https_feed.id
    assert ctx.query(Feed).count() == 1


def test_ensure_feed_scheme_upgrade_stores_https(ctx, web):
    from test_fetch_helpers import FakeResponse

    body = fixture_bytes("rss20_articles.xml")
    web.route("http://up.example/feed", lambda url, h: FakeResponse("https://up.example/feed", 200, body,
                                                                    {"Content-Type": "application/rss+xml"}))
    web.route("https://up.example/feed", body, content_type="application/rss+xml")
    feed = ensure_feed(ctx, "http://up.example/feed")
    assert feed.url == "https://up.example/feed"
    assert ensure_feed(ctx, "https://up.example/feed").id == feed.id


def test_new_feed_with_artwork_defers_favicon_lookup(ctx, web, monkeypatch):
    """Regression: subscribing to a podcast whose website is slow took ~17s (of the ~20s budget)
    because the site page + favicon were fetched synchronously although the feed has artwork
    (and item thumbnails made it worse: ~28s for Darknet Diaries). Both are now cached on the
    fetch pool right after ensure_feed returns."""
    import time as _time

    real_async = fetcher._cache_images_async
    deferred = []
    monkeypatch.setattr(fetcher, "_cache_images_async", lambda *a: deferred.append(a))
    web.feed(POD, "podcast_itunes.xml")
    web.image("https://pod.example.com/art/show-3000.jpg", png_bytes((120, 20, 160), (1200, 1200)))
    feed = ensure_feed(ctx, POD)
    assert feed.image_path  # artwork still cached synchronously
    site = feed.site_url
    assert len(deferred) == 1 and deferred[0][1] == feed.id and deferred[0][3]  # favicon deferred
    fetched = [u for u, _h in web.calls]
    assert site not in fetched and not any("favicon" in u for u in fetched)  # nothing inline
    thumbs = [u for _id, u in deferred[0][2]]
    assert "https://pod.example.com/art/ep12.jpg" in thumbs and not set(thumbs) & set(fetched)
    ctx.commit()

    web.route(site, b'<html><head><link rel="icon" sizes="64x64" href="/fav.png"></head></html>',
              content_type="text/html")
    web.image(site.rstrip("/") + "/fav.png", png_bytes((10, 200, 10), (64, 64)))
    real_async(*deferred[0])
    deadline = _time.time() + 5
    while fetcher.inflight_feed_ids() and _time.time() < deadline:
        _time.sleep(0.02)
    ctx.expire_all()
    assert ctx.get(Feed, feed.id).favicon_path


def test_ensure_feed_parses_feed_once(ctx, web, monkeypatch):
    """Perf regression: the initial subscribe parsed the document twice (detection + refresh);
    a 2000-episode podcast took ~9s per parse."""
    from app.services import discovery

    n = {"parse": 0}
    real = fetcher.parse_feed_bytes

    def counting(*a, **k):
        n["parse"] += 1
        return real(*a, **k)

    monkeypatch.setattr(fetcher, "parse_feed_bytes", counting)
    web.feed(RSS, "rss20_articles.xml")
    feed = ensure_feed(ctx, RSS)
    assert feed.title == "Example Tech Daily" and n["parse"] == 1
    assert discovery.parse_feed_bytes is real


def test_opaque_guid_is_not_turned_into_a_fake_url(ctx, web):
    url = "https://guids.example.com/feed.xml"
    body = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>G</title><link>https://guids.example.com/</link>
<item><title>Opaque</title><guid>abc123</guid><description>x</description></item>
<item><title>Tag</title><guid>tag:guids.example.com,2026:2</guid><description>y</description></item>
<item><title>Permalink</title><guid>https://guids.example.com/p/3</guid><description>z</description></item>
</channel></rss>"""
    web.route(url, body, content_type="application/rss+xml")
    feed = ensure_feed(ctx, url)
    by_title = {i.title: i for i in ctx.execute(select(Item).where(Item.feed_id == feed.id)).scalars()}
    assert by_title["Opaque"].url is None
    assert by_title["Tag"].url is None
    assert by_title["Permalink"].url == "https://guids.example.com/p/3"
