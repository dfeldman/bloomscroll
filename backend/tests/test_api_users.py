from test_api_helpers import add_feed, add_items, set_state, subscribe

from app.db import session_scope
from app.models import Feed, ItemState


def test_list_and_me_default_user(client):
    r = client.get("/api/v1/users")
    assert r.status_code == 200
    users = r.get_json()
    assert len(users) == 1
    assert set(users[0]) == {"id", "name", "avatar_color", "created_at"}
    assert users[0]["created_at"].endswith("Z")
    me = client.get("/api/v1/me").get_json()
    assert me["id"] == users[0]["id"]


def test_create_update_delete_user(client):
    r = client.post("/api/v1/users", json={"name": "Alice", "avatar_color": "#112233"})
    assert r.status_code == 201
    alice = r.get_json()
    assert alice["name"] == "Alice" and alice["avatar_color"] == "#112233"

    assert client.post("/api/v1/users", json={"name": "alice"}).status_code == 409
    r = client.post("/api/v1/users", json={})
    assert r.status_code == 400 and r.get_json()["error"]["code"] == "bad_request"

    r = client.patch(f"/api/v1/users/{alice['id']}", json={"name": "Alicia"})
    assert r.status_code == 200 and r.get_json()["name"] == "Alicia"
    assert client.patch(f"/api/v1/users/{alice['id']}", json={"name": "Me"}).status_code == 409
    assert client.patch("/api/v1/users/999", json={"name": "x"}).status_code == 404

    # acting user via header / query
    assert client.get("/api/v1/me", headers={"X-User-Id": str(alice["id"])}).get_json()["name"] == "Alicia"
    assert client.get(f"/api/v1/me?user={alice['id']}").get_json()["name"] == "Alicia"
    r = client.get("/api/v1/me", headers={"X-User-Id": "999"})
    assert r.status_code == 404 and r.get_json()["error"]["code"] == "unknown_user"

    assert client.delete(f"/api/v1/users/{alice['id']}").status_code == 204
    assert len(client.get("/api/v1/users").get_json()) == 1


def test_cannot_delete_last_user(client):
    me = client.get("/api/v1/me").get_json()
    r = client.delete(f"/api/v1/users/{me['id']}")
    assert r.status_code == 400


def test_delete_user_removes_orphan_feeds_but_keeps_shared(client):
    bob = client.post("/api/v1/users", json={"name": "Bob"}).get_json()["id"]
    shared = add_feed("https://shared.example/feed")
    solo = add_feed("https://solo.example/feed")
    subscribe(1, shared)
    subscribe(bob, shared)
    subscribe(bob, solo)
    item = add_items(shared, 1)[0]
    set_state(bob, item, read=True)
    assert client.delete(f"/api/v1/users/{bob}").status_code == 204
    with session_scope() as s:
        assert s.get(Feed, shared) is not None
        assert s.get(Feed, solo) is None
        assert s.query(ItemState).filter_by(user_id=bob).count() == 0


def test_settings_defaults_and_merge(client):
    s = client.get("/api/v1/me/settings").get_json()
    assert s["appearance"]["theme"] == "auto"
    assert s["reading"]["default_view"] == "cards"
    assert s["podcast"]["skip_forward_seconds"] == 30

    r = client.patch("/api/v1/me/settings", json={
        "appearance": {"theme": "midnight", "custom_themes": [{"id": "x"}]},
        "podcast": {"playback_rate": 1.5},
        "experimental": {"foo": 1},
    })
    assert r.status_code == 200
    s = r.get_json()
    assert s["appearance"]["theme"] == "midnight"
    assert s["appearance"]["reading_font"] == "newsreader"  # untouched default kept
    assert s["appearance"]["custom_themes"] == [{"id": "x"}]
    assert s["podcast"] == {"playback_rate": 1.5, "skip_back_seconds": 15,
                            "skip_forward_seconds": 30, "auto_mark_played": True}
    assert s["experimental"] == {"foo": 1}

    # second patch merges over stored values, one level deep
    s = client.patch("/api/v1/me/settings", json={"appearance": {"density": "compact"}}).get_json()
    assert s["appearance"]["theme"] == "midnight"
    assert s["appearance"]["density"] == "compact"
    assert s["experimental"] == {"foo": 1}
    assert client.get("/api/v1/me/settings").get_json() == s


def test_settings_are_per_user(client):
    bob = client.post("/api/v1/users", json={"name": "Bob"}).get_json()["id"]
    client.patch("/api/v1/me/settings", json={"reading": {"hide_read": False}}, headers={"X-User-Id": str(bob)})
    assert client.get("/api/v1/me/settings").get_json()["reading"]["hide_read"] is True
    assert client.get("/api/v1/me/settings", headers={"X-User-Id": str(bob)}).get_json()["reading"]["hide_read"] is False


def test_settings_sections_stay_objects(client):
    """Regression: PATCH {"appearance": null} / {"reading": "x"} stored a non-object section and
    GET /me/settings then returned appearance=null, breaking the UserSettings shape."""
    r = client.patch("/api/v1/me/settings", json={"reading": "x"})
    assert r.status_code == 400 and r.get_json()["error"]["code"] == "bad_request"
    client.patch("/api/v1/me/settings", json={"appearance": {"theme": "midnight"}})
    r = client.patch("/api/v1/me/settings", json={"appearance": None, "extra": None})
    assert r.status_code == 200
    body = r.get_json()
    assert body["appearance"]["theme"] == "auto"  # reset to defaults
    assert body["appearance"]["ui_font"] == "inter" and body["extra"] is None
    assert client.get("/api/v1/me/settings").get_json()["appearance"]["theme"] == "auto"


def test_delete_user_removes_orphan_feed_media(client, app, monkeypatch):
    """Deleting a user drops feeds nobody else follows *and* their cached media files
    (previously only the rows were bulk-deleted, leaving the files behind)."""
    from test_api_helpers import add_feed, add_items, add_user, subscribe

    from app.db import session_scope
    from app.models import Feed, Item
    from app.services import images

    deleted = []
    monkeypatch.setattr(images, "delete_media", lambda p: deleted.append(p))
    uid = add_user("Leaver")
    mine = add_feed("https://mine.example/feed", image_path="feeds/mine.webp")
    shared = add_feed("https://shared.example/feed", image_path="feeds/shared.webp")
    add_items(mine, 1, image_path="items/mine-1.webp")
    subscribe(uid, mine)
    subscribe(uid, shared)
    subscribe(1, shared)
    assert client.delete(f"/api/v1/users/{uid}").status_code == 204
    with session_scope() as s:
        assert s.get(Feed, mine) is None and s.get(Feed, shared) is not None
        assert s.query(Item).filter_by(feed_id=mine).count() == 0
    assert sorted(deleted) == ["feeds/mine.webp", "items/mine-1.webp"]
