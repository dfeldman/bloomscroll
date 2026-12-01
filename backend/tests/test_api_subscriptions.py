import io
from dataclasses import dataclass

from test_api_helpers import add_feed, add_items, add_user, ensure_exc, fake_service, subscribe

from app.db import session_scope
from app.models import Feed, Item, Subscription

SUB_KEYS = {
    "id", "feed_id", "title", "custom_title", "feed_title", "url", "site_url", "description", "author",
    "language", "kind", "format", "image_url", "image_color", "favicon_url", "has_custom_image",
    "collection_ids", "position", "prefs", "unread_count", "total_count", "last_fetched_at",
    "last_success_at", "last_error", "error_count", "next_fetch_at", "fetch_interval_minutes",
    "retention_days", "created_at",
}


def _fake_fetcher(monkeypatch):
    calls = {"ensure": [], "refresh": []}
    mod = fake_service(monkeypatch, "fetcher")
    fetch_error = ensure_exc(mod, "FetchError")

    def ensure_feed(session, url, *, fetch=True, title=None):
        calls["ensure"].append(url)
        if "bad" in url:
            raise fetch_error("no feed here")
        real = url.replace("site.example/", "site.example/feed.xml") if url.endswith("site.example/") else url
        feed = session.query(Feed).filter_by(url=real).one_or_none()
        if feed is None:
            feed = Feed(url=real, title="Fetched Title", kind="article", format="atom10")
            session.add(feed)
            session.flush()
            session.add(Item(feed_id=feed.id, guid="g1", title="first"))
            session.flush()
        return feed

    @dataclass
    class RR:
        new_items: int
        error: str | None

    def refresh_feed(session, feed, *, force=False):
        calls["refresh"].append((feed.id, force))
        feed.last_error = None
        session.add(Item(feed_id=feed.id, guid=f"r{len(calls['refresh'])}", title="new"))
        session.flush()
        return RR(1, None)

    monkeypatch.setattr(mod, "ensure_feed", ensure_feed, raising=False)
    monkeypatch.setattr(mod, "refresh_feed", refresh_feed, raising=False)
    return calls


def test_create_subscription(client, monkeypatch):
    calls = _fake_fetcher(monkeypatch)
    cid = client.post("/api/v1/collections", json={"name": "Tech"}).get_json()["id"]
    r = client.post("/api/v1/subscriptions", json={"url": "https://site.example/", "collection_ids": [cid]})
    assert r.status_code == 201, r.get_json()
    sub = r.get_json()
    assert set(sub) == SUB_KEYS
    assert sub["url"] == "https://site.example/feed.xml"
    assert sub["title"] == "Fetched Title" and sub["custom_title"] is None
    assert sub["collection_ids"] == [cid]
    assert sub["unread_count"] == 1 and sub["total_count"] == 1
    assert sub["prefs"] == {} and sub["has_custom_image"] is False

    # already subscribed (by resolved feed url, and by page url)
    r = client.post("/api/v1/subscriptions", json={"url": "https://site.example/feed.xml"})
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "conflict"
    assert client.post("/api/v1/subscriptions", json={"url": "https://site.example/"}).status_code == 409

    r = client.post("/api/v1/subscriptions", json={"url": "https://bad.example/"})
    assert r.status_code == 422 and r.get_json()["error"]["code"] == "fetch_failed"
    assert client.post("/api/v1/subscriptions", json={}).status_code == 400
    assert client.post("/api/v1/subscriptions", json={"url": "https://x.example/f", "collection_ids": [999]}).status_code == 400

    # custom title on create; second sub positioned after the first
    r = client.post("/api/v1/subscriptions", json={"url": "https://two.example/rss", "title": "Two"})
    assert r.get_json()["title"] == "Two" and r.get_json()["custom_title"] == "Two"
    assert r.get_json()["position"] == sub["position"] + 1
    assert len(calls["ensure"]) >= 3


def test_shared_feed_between_users(client, monkeypatch):
    _fake_fetcher(monkeypatch)
    bob = add_user("Bob")
    a = client.post("/api/v1/subscriptions", json={"url": "https://s.example/rss"}).get_json()
    b = client.post("/api/v1/subscriptions", json={"url": "https://s.example/rss"},
                    headers={"X-User-Id": str(bob)}).get_json()
    assert a["feed_id"] == b["feed_id"] and a["id"] != b["id"]
    # first unsubscribe keeps the feed, the last one deletes it
    assert client.delete(f"/api/v1/subscriptions/{a['id']}").status_code == 204
    with session_scope() as s:
        assert s.get(Feed, a["feed_id"]) is not None
    assert client.delete(f"/api/v1/subscriptions/{b['id']}", headers={"X-User-Id": str(bob)}).status_code == 204
    with session_scope() as s:
        assert s.get(Feed, a["feed_id"]) is None
        assert s.query(Item).filter_by(feed_id=a["feed_id"]).count() == 0
    assert client.get(f"/api/v1/subscriptions/{a['id']}").status_code == 404


def test_patch_subscription(client):
    f = add_feed("https://p.example/feed", title="P", image_remote_url="https://img/x.png")
    sid = subscribe(1, f)
    c1 = client.post("/api/v1/collections", json={"name": "c1"}).get_json()["id"]
    c2 = client.post("/api/v1/collections", json={"name": "c2"}).get_json()["id"]
    r = client.patch(f"/api/v1/subscriptions/{sid}", json={
        "custom_title": "Mine", "collection_ids": [c1, c2], "position": 5, "prefs": {"view": "magazine"},
        "fetch_interval_minutes": 15, "retention_days": 0,
    })
    assert r.status_code == 200
    j = r.get_json()
    assert j["title"] == "Mine" and j["feed_title"] == "P"
    assert j["collection_ids"] == sorted([c1, c2])
    assert j["position"] == 5 and j["prefs"] == {"view": "magazine"}
    assert j["fetch_interval_minutes"] == 15 and j["retention_days"] == 0
    assert j["image_url"] == "https://img/x.png"
    with session_scope() as s:
        assert s.get(Feed, f).fetch_interval_minutes == 15

    j = client.patch(f"/api/v1/subscriptions/{sid}", json={"custom_title": None, "collection_ids": [],
                                                           "fetch_interval_minutes": None}).get_json()
    assert j["title"] == "P" and j["collection_ids"] == [] and j["fetch_interval_minutes"] is None
    assert j["retention_days"] == 0
    assert client.patch(f"/api/v1/subscriptions/{sid}", json={"retention_days": -1}).status_code == 400
    assert client.patch(f"/api/v1/subscriptions/{sid}", json={"prefs": [1]}).status_code == 400
    bob = add_user("Bob")
    assert client.patch(f"/api/v1/subscriptions/{sid}", json={"position": 1},
                        headers={"X-User-Id": str(bob)}).status_code == 404


def test_image_url_preference(client):
    f = add_feed("https://i.example/feed", favicon_path="favicons/f.png")
    sid = subscribe(1, f)
    j = client.get(f"/api/v1/subscriptions/{sid}").get_json()
    assert j["image_url"] == "/media/favicons/f.png" and j["favicon_url"] == "/media/favicons/f.png"
    with session_scope() as s:
        s.get(Feed, f).image_path = "feeds/x.webp"
        s.get(Feed, f).image_color = "#000000"
    assert client.get(f"/api/v1/subscriptions/{sid}").get_json()["image_url"] == "/media/feeds/x.webp"
    with session_scope() as s:
        sub = s.get(Subscription, sid)
        sub.custom_image_path = "custom/c.webp"
        sub.custom_image_color = "#ffffff"
    j = client.get(f"/api/v1/subscriptions/{sid}").get_json()
    assert j["image_url"] == "/media/custom/c.webp" and j["image_color"] == "#ffffff" and j["has_custom_image"]


def test_refresh(client, monkeypatch):
    calls = _fake_fetcher(monkeypatch)
    f = add_feed("https://r.example/feed")
    sid = subscribe(1, f)
    r = client.post(f"/api/v1/subscriptions/{sid}/refresh")
    assert r.status_code == 200
    assert calls["refresh"] == [(f, True)]
    assert r.get_json()["total_count"] == 1


def test_image_upload_and_delete(client, monkeypatch):
    deleted = []

    @dataclass
    class CachedImage:
        path: str
        color: str | None

    def save(fs):
        data = fs.read()
        if not data.startswith(b"\x89PNG"):
            raise ValueError("not an image")
        return CachedImage(path="custom/new.webp", color="#abcdef")

    fake_service(monkeypatch, "images", save_uploaded_image=save, delete_media=lambda p: deleted.append(p))
    sid = subscribe(1, add_feed("https://u.example/feed"))
    r = client.post(f"/api/v1/subscriptions/{sid}/image",
                    data={"file": (io.BytesIO(b"\x89PNG...."), "a.png")}, content_type="multipart/form-data")
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["image_url"] == "/media/custom/new.webp" and r.get_json()["image_color"] == "#abcdef"
    r = client.post(f"/api/v1/subscriptions/{sid}/image",
                    data={"file": (io.BytesIO(b"nope"), "a.png")}, content_type="multipart/form-data")
    assert r.status_code == 400
    assert client.post(f"/api/v1/subscriptions/{sid}/image").status_code == 400
    r = client.delete(f"/api/v1/subscriptions/{sid}/image")
    assert r.get_json()["has_custom_image"] is False
    assert deleted == ["custom/new.webp"]


def test_discover(client, monkeypatch):
    fake_service(monkeypatch, "discovery", discover_feeds=lambda url: [
        {"url": url + "feed", "title": "T", "kind": "article", "format": "rss20"}])
    r = client.post("/api/v1/discover", json={"url": "https://d.example/"})
    assert r.get_json() == {"feeds": [{"url": "https://d.example/feed", "title": "T", "kind": "article", "format": "rss20"}]}
    assert client.post("/api/v1/discover", json={}).status_code == 400

    def boom(url):
        raise RuntimeError("dns")

    fake_service(monkeypatch, "discovery", discover_feeds=boom)
    assert client.post("/api/v1/discover", json={"url": "https://d.example/"}).status_code == 422


def test_suggest_collections(client, monkeypatch):
    mod = fake_service(monkeypatch, "ai")
    disabled = ensure_exc(mod, "AIDisabled")
    sid = subscribe(1, add_feed("https://ai.example/feed"))
    monkeypatch.setattr(mod, "suggest_collections",
                        lambda s, u, sub: [{"collection_id": None, "name": "Science", "confidence": 0.9}], raising=False)
    r = client.post(f"/api/v1/subscriptions/{sid}/suggest-collections")
    assert r.get_json() == {"suggestions": [{"collection_id": None, "name": "Science", "confidence": 0.9}]}

    def off(*a):
        raise disabled("AI is off")

    monkeypatch.setattr(mod, "suggest_collections", off, raising=False)
    r = client.post(f"/api/v1/subscriptions/{sid}/suggest-collections")
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "ai_disabled"


def test_list_subscriptions_counts(client):
    f1, f2 = add_feed("https://l1.example/f", title="B"), add_feed("https://l2.example/f", title="A")
    s1, s2 = subscribe(1, f1, position=1), subscribe(1, f2, position=0)
    add_items(f1, 4)
    subs = client.get("/api/v1/subscriptions").get_json()
    assert [s["id"] for s in subs] == [s2, s1]
    assert subs[1]["unread_count"] == 4 and subs[0]["unread_count"] == 0 and subs[0]["total_count"] == 0


def _racing_fetcher(monkeypatch, *, winner_user=None):
    """ensure_feed that loses the race: while it 'fetches', a concurrent request commits the
    same Feed (and, if winner_user is given, that user's Subscription to it)."""
    mod = fake_service(monkeypatch, "fetcher")
    ensure_exc(mod, "FetchError")
    state = {"raced": False}

    def ensure_feed(session, url, *, fetch=True, title=None):
        feed = session.query(Feed).filter_by(url=url).one_or_none()
        if feed is not None:
            return feed
        if not state["raced"]:
            state["raced"] = True
            with session_scope() as other:  # the concurrent winner
                f = Feed(url=url, title="Winner", kind="article")
                other.add(f)
                other.flush()
                if winner_user is not None:
                    other.add(Subscription(user_id=winner_user, feed_id=f.id, prefs={}))
        feed = Feed(url=url, title="Loser", kind="article")
        session.add(feed)
        session.flush()  # IntegrityError: feeds.url is unique
        return feed

    monkeypatch.setattr(mod, "ensure_feed", ensure_feed, raising=False)


def test_create_subscription_race_with_other_user_reuses_feed(client, monkeypatch):
    """Regression: two users subscribing to the same new feed at once -> one got a 500."""
    other = add_user("Other")
    _racing_fetcher(monkeypatch, winner_user=other)
    r = client.post("/api/v1/subscriptions", json={"url": "https://race.example/feed"})
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["feed_title"] == "Winner"
    with session_scope() as s:
        assert s.query(Feed).filter_by(url="https://race.example/feed").count() == 1
        assert s.query(Subscription).count() == 2


def test_create_subscription_double_submit_is_409_not_500(client, monkeypatch):
    """Regression: a double-clicked Subscribe produced a 500 for the second request."""
    _racing_fetcher(monkeypatch, winner_user=1)
    r = client.post("/api/v1/subscriptions", json={"url": "https://race.example/feed"})
    assert r.status_code == 409, r.get_json()
    assert r.get_json()["error"]["code"] == "conflict"
    assert "subscription_id" in r.get_json()["error"]["details"]


def test_collection_and_user_name_races_are_409(client, monkeypatch):
    """Regression: concurrent creates with the same name passed the pre-check and hit the
    UNIQUE constraint -> 500. Simulate by bypassing the pre-check."""
    import app.api.collections as cols
    import app.api.users as users_api

    assert client.post("/api/v1/collections", json={"name": "Race"}).status_code == 201
    real_apply = cols._apply_fields

    def no_dup_check(c, body, user_id):
        c.name = body["name"]

    monkeypatch.setattr(cols, "_apply_fields", no_dup_check)
    r = client.post("/api/v1/collections", json={"name": "Race"})
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "conflict"
    monkeypatch.setattr(cols, "_apply_fields", real_apply)

    assert client.post("/api/v1/users", json={"name": "Twin"}).status_code == 201
    monkeypatch.setattr(users_api, "_ensure_unique_name", lambda name, exclude_id=None: None)
    r = client.post("/api/v1/users", json={"name": "Twin"})
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "conflict"


def test_patch_interval_reschedules_next_fetch(app, client):
    from datetime import timedelta

    from app.db import session_scope
    from app.models import Feed, Subscription, User, utcnow

    with session_scope() as s:
        u = s.query(User).first()
        now = utcnow()
        f = Feed(url="https://example.com/interval.xml", title="I", last_fetched_at=now - timedelta(minutes=10),
                 next_fetch_at=now + timedelta(hours=23), error_count=0)
        s.add(f)
        s.flush()
        sub = Subscription(user_id=u.id, feed_id=f.id)
        s.add(sub)
        s.flush()
        sid = sub.id
    r = client.patch(f"/api/v1/subscriptions/{sid}", json={"fetch_interval_minutes": 15})
    assert r.status_code == 200
    nxt = r.get_json()["next_fetch_at"]
    from datetime import datetime
    dt = datetime.fromisoformat(nxt.replace("Z", ""))
    assert dt <= utcnow() + timedelta(minutes=6)
