"""Tests for BE-EXPORT: OPML, CSV, EPUB, static HTML digest."""
from __future__ import annotations

import csv
import io
import re
import sys
import types
import zipfile
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image
from sqlalchemy import select

from app.db import db_session
from app.models import Collection, Feed, Item, ItemState, Subscription, User


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _png_bytes(color=(200, 80, 30), size=(64, 48), fmt="PNG"):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    return buf.getvalue()


class FakeResp:
    def __init__(self, data: bytes | None, status=200):
        self.data, self.status_code = data, status

    def iter_content(self, n):
        if self.data:
            for i in range(0, len(self.data), n):
                yield self.data[i:i + n]

    def close(self):
        pass


@pytest.fixture()
def no_network(monkeypatch):
    calls = []

    def fake_get(url, *a, **kw):
        calls.append(url)
        if "broken" in url:
            raise ConnectionError("nope")
        if url.endswith(".gif"):
            return FakeResp(_png_bytes((10, 120, 200), fmt="GIF"))
        if "notimage" in url:
            return FakeResp(b"<html>not an image</html>")
        return FakeResp(_png_bytes())

    import requests

    monkeypatch.setattr(requests, "get", fake_get)
    return calls


@pytest.fixture()
def fake_fetcher(monkeypatch):
    """Stand-in for app.services.fetcher (BE-FETCH writes the real one concurrently)."""
    mod = types.ModuleType("app.services.fetcher")
    mod.refreshed = []

    def ensure_feed(session, url, *, fetch=True, title=None):
        assert fetch is False
        if "explode" in url:
            raise ValueError("bad feed")
        feed = session.scalars(select(Feed).where(Feed.url == url)).first()
        if feed is None:
            feed = Feed(url=url, title=title, next_fetch_at=utcnow())
            session.add(feed)
            session.flush()
        return feed

    def refresh_feeds_async(ids=None):
        mod.refreshed.append(list(ids or []))
        return len(ids or [])

    mod.ensure_feed = ensure_feed
    mod.refresh_feeds_async = refresh_feeds_async
    import app.services as services_pkg

    monkeypatch.setitem(sys.modules, "app.services.fetcher", mod)
    monkeypatch.setattr(services_pkg, "fetcher", mod, raising=False)
    return mod


@pytest.fixture()
def library(app):
    """User 'Alice' with 3 feeds, 2 collections (feed A in both), items with images."""
    media = app.config["MEDIA_DIR"]
    (media / "items").mkdir(parents=True, exist_ok=True)
    (media / "feeds").mkdir(parents=True, exist_ok=True)
    (media / "items" / "local.png").write_bytes(_png_bytes((30, 160, 90)))
    (media / "feeds" / "a.png").write_bytes(_png_bytes((90, 30, 160), (120, 120)))

    with app.app_context():
        s = db_session
        u = User(name="Alice", settings={})
        s.add(u)
        s.flush()
        fa = Feed(url="https://a.example.com/feed.xml", site_url="https://a.example.com", title='Alpha & "Co" <News>',
                  image_path="feeds/a.png", image_color="#5b7cfa")
        fb = Feed(url="https://b.example.com/rss", site_url=None, title="Bravo, Inc", kind="article")
        fc = Feed(url="https://c.example.com/pod", title="Charlie Pod", kind="podcast")
        s.add_all([fa, fb, fc])
        s.flush()
        sa = Subscription(user_id=u.id, feed_id=fa.id, prefs={}, position=1)
        sb = Subscription(user_id=u.id, feed_id=fb.id, prefs={}, position=2, custom_title='My "Bravo", custom')
        sc = Subscription(user_id=u.id, feed_id=fc.id, prefs={}, position=3)
        s.add_all([sa, sb, sc])
        c1 = Collection(user_id=u.id, name="Tech", position=1)
        c2 = Collection(user_id=u.id, name="Daily & More", position=2)
        s.add_all([c1, c2])
        s.flush()
        sa.collections.extend([c1, c2])
        sb.collections.append(c2)
        now = utcnow()
        items = []
        items.append(Item(feed_id=fa.id, guid="a1", url="https://a.example.com/1", title="<script>alert(1)</script> First",
                          author="Ann", published_at=now - timedelta(hours=3),
                          content_html='<p>Hello <b>world</b></p><img src="/media/items/local.png" alt="local">'
                                       '<p><img src="https://img.example.com/remote.jpg"><br>text</p>'
                                       '<script>alert("x")</script><iframe src="https://evil.example.com"></iframe>'
                                       '<img src="https://broken.example.com/x.png">'
                                       '<img src="https://img.example.com/anim.gif">',
                          excerpt="Hello world", image_remote_url="https://img.example.com/hero.jpg"))
        items.append(Item(feed_id=fa.id, guid="a2", url="https://a.example.com/2", title="Second Alpha",
                          published_at=now - timedelta(hours=1), content_html="<p>Two &amp; more<br>lines</p>",
                          excerpt="Two"))
        items.append(Item(feed_id=fb.id, guid="b1", url="https://b.example.com/1", title="Bravo story",
                          published_at=now - timedelta(hours=2),
                          content_html='<p onclick="evil()">Bravo <a href="javascript:alert(1)">bad</a> '
                                       '<a href="https://ok.example.com">ok</a></p>'
                                       '<form><input name=x></form><p>Unclosed <em>tag',
                          excerpt="Bravo"))
        items.append(Item(feed_id=fb.id, guid="b-old", url="https://b.example.com/old", title="Old read story",
                          published_at=now - timedelta(days=3), content_html="<p>old</p>"))
        items.append(Item(feed_id=fc.id, guid="c1", url="https://c.example.com/ep1", title="Episode 1",
                          published_at=now - timedelta(days=2), content_html="<p>Show notes</p>",
                          enclosure_url="https://c.example.com/ep1.mp3", enclosure_type="audio/mpeg"))
        s.add_all(items)
        s.flush()
        s.add(ItemState(user_id=u.id, item_id=items[3].id, read=True, read_at=now))
        s.commit()
        ids = dict(user=u.id, fa=fa.id, fb=fb.id, fc=fc.id, sa=sa.id, sb=sb.id, sc=sc.id, c1=c1.id, c2=c2.id,
                   items=[i.id for i in items])
    return ids


def H(uid):
    return {"X-User-Id": str(uid)}


# ============================================================================ OPML


def test_opml_export_structure(client, library):
    r = client.get("/api/v1/export/opml", headers=H(library["user"]))
    assert r.status_code == 200
    assert "bloomscroll-subscriptions.opml" in r.headers["Content-Disposition"]
    assert r.mimetype == "text/x-opml"
    assert r.headers["Content-Type"] == "text/x-opml; charset=utf-8"
    from lxml import etree

    root = etree.fromstring(r.data)
    assert root.get("version") == "2.0"
    assert root.findtext("head/title") == "BloomScroll subscriptions"
    assert root.findtext("head/dateCreated")
    body = root.find("body")
    folders = {o.get("text"): o for o in body.findall("outline") if o.get("xmlUrl") is None}
    assert set(folders) == {"Tech", "Daily & More"}
    assert [o.get("xmlUrl") for o in folders["Tech"]] == ["https://a.example.com/feed.xml"]
    assert {o.get("xmlUrl") for o in folders["Daily & More"]} == {"https://a.example.com/feed.xml", "https://b.example.com/rss"}
    top = [o for o in body.findall("outline") if o.get("xmlUrl")]
    assert [o.get("xmlUrl") for o in top] == ["https://c.example.com/pod"]
    a = folders["Tech"][0]
    assert a.get("type") == "rss" and a.get("title") == 'Alpha & "Co" <News>' and a.get("htmlUrl") == "https://a.example.com"
    assert b"&lt;News&gt;" in r.data  # escaped in the raw XML


def test_opml_round_trip(client, app, library, fake_fetcher):
    data = client.get("/api/v1/export/opml", headers=H(library["user"])).data
    with app.app_context():
        bob = User(name="Bob", settings={})
        db_session.add(bob)
        db_session.commit()
        bob_id = bob.id
    r = client.post("/api/v1/import/opml", headers=H(bob_id),
                    data={"file": (io.BytesIO(data), "subs.opml")}, content_type="multipart/form-data")
    assert r.status_code == 200, r.json
    assert r.json == {"imported": 3, "skipped": 0, "collections_created": 2, "errors": []}
    # all feeds already existed → nothing newly created needing a fetch... except they were never fetched
    assert fake_fetcher.refreshed and set(fake_fetcher.refreshed[0]) == {library["fa"], library["fb"], library["fc"]}
    with app.app_context():
        subs = db_session.scalars(select(Subscription).where(Subscription.user_id == bob_id)).all()
        by_feed = {s.feed_id: s for s in subs}
        assert {c.name for c in by_feed[library["fa"]].collections} == {"Tech", "Daily & More"}
        assert {c.name for c in by_feed[library["fb"]].collections} == {"Daily & More"}
        assert by_feed[library["fc"]].collections == []
        assert by_feed[library["fb"]].custom_title == 'My "Bravo", custom'
        assert by_feed[library["fa"]].custom_title is None
    # importing again → everything skipped, no new collections
    r = client.post("/api/v1/import/opml", headers=H(bob_id),
                    data={"file": (io.BytesIO(data), "subs.opml")}, content_type="multipart/form-data")
    assert r.json == {"imported": 0, "skipped": 3, "collections_created": 0, "errors": []}


MESSY_OPML = b"""<?xml version="1.0" encoding="ISO-8859-1"?>
<opml version="1.0">
<head><title>Exported from SomeReader</title></head>
<body>
  <outline text="NEWS" >
     <outline text="World">
        <outline type="rss" xmlURL="https://world.example.com/rss" text="World &amp; Co"/>
     </outline>
     <outline type="rss" xmlurl="https://news.example.com/feed" />
     <outline type="rss" xmlUrl="https://news.example.com/feed" title="Dup"/>
  </outline>
  <outline title="tech" text="Tech">
     <outline xmlUrl="https://tech.example.com/atom" title="Tech Atom"/>
     <outline xmlUrl="javascript:alert(1)" title="Bad"/>
     <outline xmlUrl="https://explode.example.com/rss" title="Explodes"/>
  </outline>
  <outline type="rss" xmlUrl="feed://flat.example.com/rss.xml" text="Flat"/>
  <outline text="just a note"/>
  <outline type="link" url="https://not-a-feed.example.com" text="link"/>
  <outline type="rss" xmlUrl="https://unclosed.example.com/rss" text="Unclosed &amp; broken" >
</body>
"""


def test_opml_import_messy(client, app, library, fake_fetcher):
    r = client.post("/api/v1/import/opml", headers=H(library["user"]),
                    data={"file": (io.BytesIO(MESSY_OPML), "x.opml")}, content_type="multipart/form-data")
    assert r.status_code == 200, r.json
    j = r.json
    urls_err = {e["url"] for e in j["errors"]}
    assert "https://explode.example.com/rss" in urls_err
    assert any(u.startswith("javascript:") for u in urls_err)
    # world, news, tech (matches existing 'Tech' case-insensitively), flat, unclosed
    assert j["imported"] == 5
    assert j["skipped"] == 0
    # NEWS, World created; "tech" matches existing "Tech"
    assert j["collections_created"] == 2
    with app.app_context():
        colls = {c.name: c for c in db_session.scalars(select(Collection).where(Collection.user_id == library["user"]))}
        assert "Tech" in colls and "tech" not in colls
        assert {"NEWS", "World"} <= set(colls)
        feeds = {f.url: f for f in db_session.scalars(select(Feed))}
        assert "https://flat.example.com/rss.xml" in feeds
        assert feeds["https://world.example.com/rss"].title == "World & Co"
        tech_urls = {s.feed.url for s in colls["Tech"].subscriptions}
        assert "https://tech.example.com/atom" in tech_urls
        world_urls = {s.feed.url for s in colls["World"].subscriptions}
        assert world_urls == {"https://world.example.com/rss"}


def test_opml_import_garbage(client, library, fake_fetcher):
    for payload in (b"", b"\x00\x01garbage", b"<html><body><p>hi</p></body></html>", b"not xml at all {"):
        r = client.post("/api/v1/import/opml", headers=H(library["user"]),
                        data={"file": (io.BytesIO(payload), "x.opml")}, content_type="multipart/form-data")
        assert r.status_code == 400, payload
        assert r.json["error"]["code"] == "bad_request"
    r = client.post("/api/v1/import/opml", headers=H(library["user"]), data={}, content_type="multipart/form-data")
    assert r.status_code == 400


# ============================================================================ CSV


def test_csv_export(client, library):
    r = client.get("/api/v1/export/csv", headers=H(library["user"]))
    assert r.status_code == 200
    assert r.mimetype == "text/csv"
    assert r.headers["Content-Type"] == "text/csv; charset=utf-8"
    assert "attachment" in r.headers["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(r.data.decode("utf-8"))))
    assert rows[0] == ["title", "url", "site_url", "kind", "collections"]
    by_url = {row[1]: row for row in rows[1:]}
    assert by_url["https://a.example.com/feed.xml"] == [
        'Alpha & "Co" <News>', "https://a.example.com/feed.xml", "https://a.example.com", "article", "Daily & More;Tech"]
    assert by_url["https://b.example.com/rss"][0] == 'My "Bravo", custom'
    assert by_url["https://b.example.com/rss"][2] == ""
    assert by_url["https://c.example.com/pod"][3:] == ["podcast", ""]
    assert '"My ""Bravo"", custom"' in r.data.decode()


# ============================================================================ EPUB


def _epub(client, uid, **params):
    qs = "&".join(f"{k}={v}" for k, v in params.items())
    return client.get(f"/api/v1/export/ebook?{qs}", headers=H(uid))


def test_epub_export(client, app, library, no_network):
    r = _epub(client, library["user"])
    assert r.status_code == 200, r.data[:300]
    assert r.mimetype == "application/epub+zip"
    assert re.search(r'filename="bloomscroll-unread-\d{4}-\d{2}-\d{2}\.epub"', r.headers["Content-Disposition"])
    z = zipfile.ZipFile(io.BytesIO(r.data))
    first = z.infolist()[0]
    assert first.filename == "mimetype" and first.compress_type == zipfile.ZIP_STORED
    assert z.read("mimetype") == b"application/epub+zip"
    names = z.namelist()
    assert "EPUB/nav.xhtml" in names
    chapters = [n for n in names if re.match(r"EPUB/item_\d+\.xhtml", n)]
    assert len(chapters) == 4  # 5 items, one already read
    images = [n for n in names if n.startswith("EPUB/images/img")]
    # local + remote.jpg + anim.gif (converted) + hero.jpg ; broken dropped
    assert len(images) == 4
    assert all(n.endswith((".jpg", ".png")) for n in images)
    assert "EPUB/images/cover.jpg" in names
    from lxml import etree

    for n in chapters + ["EPUB/nav.xhtml", "EPUB/title.xhtml"]:
        etree.fromstring(z.read(n))  # well-formed XML
    first_item = library["items"][0]
    ch = z.read(f"EPUB/item_{first_item}.xhtml").decode()
    assert "<script" not in ch.replace("&lt;script", "") and "iframe" not in ch
    assert "&lt;script&gt;alert(1)&lt;/script&gt; First" in ch
    assert 'src="images/img' in ch and "broken.example.com" not in ch
    assert "Ann" in ch and "https://a.example.com/1" in ch
    bravo = z.read(f"EPUB/item_{library['items'][2]}.xhtml").decode()
    assert "javascript:" not in bravo and "onclick" not in bravo and "<form" not in bravo
    nav = z.read("EPUB/nav.xhtml").decode()
    assert "Charlie Pod" in nav and "Second Alpha" in nav and 'My "Bravo", custom' in nav
    # nested toc: feed section -> its articles
    assert re.search(r'<a href="feed_001\.xhtml">[^<]*Alpha[^<]*</a>\s*<ol>\s*<li>\s*<a href="item_%d\.xhtml">'
                     % library["items"][0], nav)
    # nothing marked read without mark_read
    with app.app_context():
        assert db_session.scalars(select(ItemState).where(ItemState.read.is_(True))).all().__len__() == 1


def test_epub_filters_and_mark_read(client, app, library, no_network):
    r = _epub(client, library["user"], kind="podcast")
    z = zipfile.ZipFile(io.BytesIO(r.data))
    assert [n for n in z.namelist() if n.startswith("EPUB/item_")] == [f"EPUB/item_{library['items'][4]}.xhtml"]

    r = _epub(client, library["user"], collection_id=library["c1"], limit=1, mark_read=1)
    assert r.status_code == 200
    assert r.headers["X-Item-Count"] == "1"
    z = zipfile.ZipFile(io.BytesIO(r.data))
    chapters = [n for n in z.namelist() if n.startswith("EPUB/item_")]
    assert chapters == [f"EPUB/item_{library['items'][1]}.xhtml"]  # newest of feed A
    with app.app_context():
        st = db_session.get(ItemState, (library["user"], library["items"][1]))
        assert st is not None and st.read is True

    r = _epub(client, library["user"], subscription_id=library["sa"], mark_read=1)
    assert r.status_code == 200
    r = _epub(client, library["user"], subscription_id=library["sa"])
    assert r.status_code == 404 and r.json["error"]["code"] == "nothing_to_export"
    assert _epub(client, library["user"], limit="abc").status_code == 400


# ============================================================================ digest


def test_digest_self_contained(client, library, no_network):
    r = client.get("/api/v1/export/digest?theme=dark&title=Morning%20Paper", headers=H(library["user"]))
    assert r.status_code == 200
    assert r.mimetype == "text/html"
    assert r.headers["Content-Type"] == "text/html; charset=utf-8"
    assert re.search(r'attachment; filename="bloomscroll-digest-\d{4}-\d{2}-\d{2}\.html"', r.headers["Content-Disposition"])
    html = r.data.decode()
    assert 'data-theme="dark"' in html
    assert "Morning Paper" in html
    assert '<meta property="og:title"' in html and 'name="viewport"' in html and '<meta charset="utf-8">' in html
    # self-contained: no external resources
    assert not re.search(r'\ssrc\s*=\s*["\']?(https?:)?//', html, re.I)
    assert not re.search(r'<link[^>]+href=["\']?(https?:)?//', html, re.I)
    assert not re.search(r"<script[^>]+src=", html, re.I)
    assert "@import" not in html and not re.search(r"url\(\s*['\"]?https?:", html)
    assert "srcset" not in html
    # items in the last 24h: a1, a2, b1 (not old/read b-old (3d), not the 2d-old podcast)
    assert "Second Alpha" in html and "Bravo story" in html
    assert "Episode 1" not in html and "Old read story" not in html
    # escaping
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; First" in html
    assert 'alert("x")' not in html and "evil.example.com" not in html
    assert "javascript:alert" not in html and "onclick" not in html
    assert len(re.findall(r"<script\b", html)) == 1  # only our own inline script
    # images inlined as data URIs, local media included
    assert html.count('src="data:image/') >= 4
    assert 'id="item-%d"' % library["items"][0] in html
    # item links remain external links
    assert 'href="https://a.example.com/1"' in html


def test_digest_filters_and_empty(client, library, no_network):
    r = client.get(f"/api/v1/export/digest?subscription_ids={library['sb']}", headers=H(library["user"]))
    html = r.data.decode()
    assert "Bravo story" in html and "Second Alpha" not in html

    r = client.get(f"/api/v1/export/digest?collection_ids={library['c1']}", headers=H(library["user"]))
    html = r.data.decode()
    assert "Second Alpha" in html and "Bravo story" not in html and "Tech" in html

    since = (utcnow() - timedelta(days=4)).replace(microsecond=0).isoformat() + "Z"
    r = client.get(f"/api/v1/export/digest?since={since}", headers=H(library["user"]))
    assert "Episode 1" in r.data.decode() and "Old read story" in r.data.decode()

    future = (utcnow() + timedelta(days=1)).replace(microsecond=0).isoformat() + "Z"
    r = client.get(f"/api/v1/export/digest?since={future}", headers=H(library["user"]))
    assert r.status_code == 200
    assert "All quiet" in r.data.decode()

    assert client.get("/api/v1/export/digest?theme=neon", headers=H(library["user"])).status_code == 400
    assert client.get("/api/v1/export/digest?collection_ids=a,b", headers=H(library["user"])).status_code == 400


def test_digest_image_budget(app, library, no_network, monkeypatch):
    from app.services import digest

    monkeypatch.setattr(digest, "IMAGE_BUDGET", 250)
    with app.app_context():
        user = db_session.get(User, library["user"])
        html = digest.build_digest_html(db_session, user)
    assert "omitted to keep this file small" in html
    assert not re.search(r'\ssrc\s*=\s*["\']?https?:', html)


def test_export_tz_param_sets_local_date(client, library, no_network):
    """Filenames/titles used the UTC date (a US evening digest titled for 'tomorrow'). With
    ?tz=<IANA> they use that zone; without it, the server's local zone."""
    from zoneinfo import ZoneInfo

    for zone in ("Pacific/Kiritimati", "Pacific/Pago_Pago"):  # UTC+14 / UTC-11: dates differ from each other
        today = datetime.now(ZoneInfo(zone))
        r = client.get(f"/api/v1/export/digest?tz={zone}", headers=H(library["user"]))
        assert r.status_code == 200
        assert f'bloomscroll-digest-{today:%Y-%m-%d}.html' in r.headers["Content-Disposition"]
        assert f"{today:%B} {today.day}, {today.year}" in r.get_data(as_text=True)
        r = _epub(client, library["user"], tz=zone)
        assert r.status_code == 200
        assert f'bloomscroll-unread-{today:%Y-%m-%d}.epub' in r.headers["Content-Disposition"]
    local = datetime.now()
    r = client.get("/api/v1/export/digest", headers=H(library["user"]))
    assert f"bloomscroll-digest-{local:%Y-%m-%d}.html" in r.headers["Content-Disposition"]
    for bad in ("Mars/Olympus", "../etc", "x" * 300):
        r = client.get(f"/api/v1/export/digest?tz={bad}", headers=H(library["user"]))
        assert r.status_code == 400 and r.get_json()["error"]["code"] == "bad_request"
        assert _epub(client, library["user"], tz=bad).status_code == 400
