from datetime import timedelta

import pytest
from test_api_helpers import (
    BASE,
    add_collection,
    add_feed,
    add_items,
    add_user,
    ensure_exc,
    fake_service,
    set_state,
    subscribe,
    tag_item,
)

from app.db import session_scope
from app.models import Item, ItemState

SUMMARY_KEYS = {
    "id", "subscription_id", "feed_id", "feed_title", "feed_image_url", "feed_image_color", "kind",
    "title", "url", "author", "excerpt", "image_url", "image_color", "published_at", "created_at",
    "word_count", "reading_minutes", "read", "starred", "enclosure", "playback_position",
    "playback_completed", "tags", "ai_summary",
}


@pytest.fixture()
def lib(client):
    """User 1 subscribes to an article feed (5 items) and a podcast (3 items).
    An unsubscribed feed has items that must never show up."""
    art = add_feed("https://art.example/feed", title="Articles", image_path="feeds/a.webp", image_color="#112233")
    pod = add_feed("https://pod.example/feed", title="Pod", kind="podcast")
    other = add_feed("https://other.example/feed", title="Other")
    s_art = subscribe(1, art)
    s_pod = subscribe(1, pod, custom_title="My Pod")
    a_items = add_items(art, 5, word_count=1200, author="Jane Roe")
    p_items = add_items(pod, 3, start=BASE + timedelta(minutes=30), enclosure_url="https://x/e.mp3",
                        enclosure_type="audio/mpeg", duration_seconds=1800, word_count=0)
    add_items(other, 4)
    c_art = add_collection(1, "Reading", [s_art])
    c_both = add_collection(1, "Everything", [s_art, s_pod])
    return dict(art=art, pod=pod, s_art=s_art, s_pod=s_pod, a=a_items, p=p_items, c_art=c_art, c_both=c_both)


def ids(resp):
    return [i["id"] for i in resp.get_json()["items"]]


def test_list_shape_and_visibility(client, lib):
    r = client.get("/api/v1/items")
    assert r.status_code == 200
    body = r.get_json()
    assert body["total"] == 8 and body["next_cursor"] is None
    assert len(body["items"]) == 8
    it = next(i for i in body["items"] if i["id"] == lib["a"][0])
    assert set(it) == SUMMARY_KEYS
    assert it["subscription_id"] == lib["s_art"] and it["kind"] == "article"
    assert it["feed_image_url"] == "/media/feeds/a.webp" and it["feed_image_color"] == "#112233"
    assert it["reading_minutes"] == 5  # 1200/230 = 5.2
    assert it["read"] is False and it["enclosure"] is None and it["tags"] == []
    assert it["published_at"].endswith("Z")
    pod = next(i for i in body["items"] if i["id"] == lib["p"][0])
    assert pod["kind"] == "podcast" and pod["feed_title"] == "My Pod"
    assert pod["enclosure"]["url"] == "https://x/e.mp3" and pod["enclosure"]["duration_seconds"] == 1800
    # newest first
    pubs = [i["published_at"] for i in body["items"]]
    assert pubs == sorted(pubs, reverse=True)
    assert "content_html" not in it


def test_include_content(client, lib):
    items = client.get("/api/v1/items?include_content=1").get_json()["items"]
    assert all("content_html" in i for i in items)


def test_filters(client, lib):
    assert sorted(ids(client.get(f"/api/v1/items?subscription_id={lib['s_art']}"))) == sorted(lib["a"])
    assert sorted(ids(client.get("/api/v1/items?kind=podcast"))) == sorted(lib["p"])
    assert sorted(ids(client.get(f"/api/v1/items?collection_id={lib['c_art']}"))) == sorted(lib["a"])
    assert len(ids(client.get(f"/api/v1/items?collection_id={lib['c_both']}"))) == 8
    assert client.get("/api/v1/items?kind=video").status_code == 400
    assert client.get("/api/v1/items?state=bogus").status_code == 400
    assert client.get("/api/v1/items?subscription_id=abc").status_code == 400

    tag_item(lib["a"][1], "space")
    tag_item(lib["p"][0], "space", source="ai")
    r = client.get("/api/v1/items?tag=space")
    assert sorted(ids(r)) == sorted([lib["a"][1], lib["p"][0]])
    tagged = next(i for i in r.get_json()["items"] if i["id"] == lib["p"][0])
    assert tagged["tags"] == [{"name": "space", "source": "ai"}]

    # q matches title/excerpt/author, case-insensitive
    assert len(ids(client.get("/api/v1/items?q=JANE"))) == 5
    with session_scope() as s:
        s.get(Item, lib["a"][2]).title = "Rocket Launch Today"
    assert ids(client.get("/api/v1/items?q=rocket")) == [lib["a"][2]]

    since = (BASE + timedelta(hours=3)).isoformat() + "Z"
    got = ids(client.get(f"/api/v1/items?since={since}&subscription_id={lib['s_art']}"))
    assert sorted(got) == sorted(lib["a"][3:])
    assert client.get("/api/v1/items?since=notadate").status_code == 400


def test_states(client, lib):
    a = lib["a"]
    set_state(1, a[0], read=True)
    set_state(1, a[1], read=False, starred=True)
    set_state(1, lib["p"][0], playback_position=42.0)
    set_state(1, lib["p"][1], playback_position=99.0, playback_completed=True, read=True)
    assert sorted(ids(client.get("/api/v1/items?state=read"))) == sorted([a[0], lib["p"][1]])
    assert len(ids(client.get("/api/v1/items?state=unread"))) == 6
    assert ids(client.get("/api/v1/items?state=starred")) == [a[1]]
    assert ids(client.get("/api/v1/items?state=in_progress")) == [lib["p"][0]]


def test_pagination_cursor(client, lib):
    seen = []
    cursor = None
    pages = 0
    while True:
        url = "/api/v1/items?limit=3" + (f"&cursor={cursor}" if cursor else "")
        body = client.get(url).get_json()
        seen += [i["id"] for i in body["items"]]
        if pages == 0:
            assert body["total"] == 8
        else:
            assert "total" not in body
        pages += 1
        cursor = body["next_cursor"]
        if not cursor:
            break
    assert pages == 3 and len(seen) == 8 and len(set(seen)) == 8
    assert seen == ids(client.get("/api/v1/items?limit=200"))

    # oldest first pages in reverse
    body = client.get("/api/v1/items?order=oldest&limit=5").get_json()
    body2 = client.get(f"/api/v1/items?order=oldest&limit=5&cursor={body['next_cursor']}").get_json()
    assert [i["id"] for i in body["items"] + body2["items"]] == list(reversed(seen))
    assert client.get("/api/v1/items?cursor=garbage!!").status_code == 400
    assert client.get("/api/v1/items?order=sideways").status_code == 400


def test_pagination_ties_on_published_at(client):
    f = add_feed("https://tie.example/feed")
    subscribe(1, f)
    created = add_items(f, 7, step_minutes=0)  # identical timestamps
    seen, cursor = [], None
    while True:
        body = client.get("/api/v1/items?limit=2" + (f"&cursor={cursor}" if cursor else "")).get_json()
        seen += [i["id"] for i in body["items"]]
        cursor = body["next_cursor"]
        if not cursor:
            break
    assert seen == sorted(created, reverse=True)


def test_get_item_detail_and_visibility(client, lib):
    r = client.get(f"/api/v1/items/{lib['a'][0]}")
    assert r.status_code == 200
    d = r.get_json()
    assert set(d) == SUMMARY_KEYS | {"content_html", "ai_summary_model", "ai_summary_at"}
    assert d["content_html"] == "<p>content 0</p>"
    assert client.get("/api/v1/items/99999").status_code == 404
    bob = add_user("Bob")
    r = client.get(f"/api/v1/items/{lib['a'][0]}", headers={"X-User-Id": str(bob)})
    assert r.status_code == 404
    assert client.get("/api/v1/items", headers={"X-User-Id": str(bob)}).get_json()["items"] == []


def test_patch_item_state_transitions(client, lib):
    iid = lib["p"][0]
    r = client.patch(f"/api/v1/items/{iid}", json={"read": True})
    assert r.status_code == 200 and r.get_json()["read"] is True
    assert "content_html" not in r.get_json()
    with session_scope() as s:
        st = s.get(ItemState, (1, iid))
        assert st.read and st.read_at is not None
    r = client.patch(f"/api/v1/items/{iid}", json={"starred": True, "playback_position": 12.5})
    j = r.get_json()
    assert j["starred"] and j["read"] and j["playback_position"] == 12.5
    r = client.patch(f"/api/v1/items/{iid}", json={"read": False, "playback_completed": True})
    j = r.get_json()
    assert j["read"] is False and j["playback_completed"] is True and j["starred"] is True
    with session_scope() as s:
        st = s.get(ItemState, (1, iid))
        assert st.read_at is None and st.starred_at is not None
    assert client.patch(f"/api/v1/items/{iid}", json={"read": "yes"}).status_code == 400
    assert client.patch(f"/api/v1/items/{iid}", json={"playback_position": -1}).status_code == 400
    assert client.patch("/api/v1/items/99999", json={"read": True}).status_code == 404


def test_states_are_per_user(client, lib):
    bob = add_user("Bob")
    subscribe(bob, lib["art"])
    client.patch(f"/api/v1/items/{lib['a'][0]}", json={"read": True})
    h = {"X-User-Id": str(bob)}
    items = client.get("/api/v1/items", headers=h).get_json()["items"]
    assert len(items) == 5 and not any(i["read"] for i in items)
    assert client.get("/api/v1/counts", headers=h).get_json()["unread"] == 5


def test_mark_read_selectors(client, lib):
    a = lib["a"]
    set_state(1, a[0], read=True)
    set_state(1, a[1], starred=True)  # existing row, unread
    r = client.post("/api/v1/items/mark-read", json={"item_ids": [a[0], a[1], a[2]]})
    assert r.get_json()["updated"] == 2
    with session_scope() as s:
        assert s.get(ItemState, (1, a[1])).starred is True  # preserved
        assert s.get(ItemState, (1, a[2])).read_at is not None

    r = client.post("/api/v1/items/mark-read", json={"subscription_id": lib["s_pod"]})
    assert r.get_json()["updated"] == 3
    assert client.get("/api/v1/counts").get_json()["podcasts_unread"] == 0

    r = client.post("/api/v1/items/mark-read", json={"kind": "podcast", "read": False})
    assert r.get_json()["updated"] == 3

    before = (BASE + timedelta(hours=3)).isoformat() + "Z"
    r = client.post("/api/v1/items/mark-read", json={"collection_id": lib["c_art"], "before": before})
    assert r.get_json()["updated"] == 1  # a[3] (a[0..2] already read, a[4] is after)

    # no selector = everything of all subscriptions (not the unsubscribed feed)
    r = client.post("/api/v1/items/mark-read", json={})
    assert r.get_json()["updated"] == 4
    assert client.get("/api/v1/counts").get_json()["unread"] == 0
    with session_scope() as s:
        assert s.query(ItemState).filter_by(user_id=1).count() == 8

    r = client.post("/api/v1/items/mark-read", json={"read": False, "item_ids": [a[0]]})
    assert r.get_json()["updated"] == 1
    # foreign item ids are ignored
    bob = add_user("Bob")
    r = client.post("/api/v1/items/mark-read", json={"item_ids": [a[1]]}, headers={"X-User-Id": str(bob)})
    assert r.get_json()["updated"] == 0
    assert client.post("/api/v1/items/mark-read", json={"item_ids": "x"}).status_code == 400


def test_counts(client, lib):
    set_state(1, lib["a"][0], read=True, starred=True)
    set_state(1, lib["p"][0], playback_position=10.0)
    c = client.get("/api/v1/counts").get_json()
    assert c["unread"] == 7 and c["starred"] == 1 and c["in_progress"] == 1 and c["podcasts_unread"] == 3
    assert c["subscriptions"] == {str(lib["s_art"]): 4, str(lib["s_pod"]): 3}
    assert c["collections"] == {str(lib["c_art"]): 4, str(lib["c_both"]): 7}
    subs = {s["id"]: s for s in client.get("/api/v1/subscriptions").get_json()}
    assert subs[lib["s_art"]]["unread_count"] == 4 and subs[lib["s_art"]]["total_count"] == 5


def test_tags_endpoint(client, lib):
    tag_item(lib["a"][0], "space")
    tag_item(lib["a"][1], "space")
    tag_item(lib["a"][1], "nasa", source="ai")
    other_items = add_items(add_feed("https://hidden.example/feed"), 3)
    for i in other_items:
        tag_item(i, "hidden")
    r = client.get("/api/v1/tags").get_json()
    assert r == [{"name": "space", "count": 2}, {"name": "nasa", "count": 1}]
    assert client.get("/api/v1/tags?q=na").get_json() == [{"name": "nasa", "count": 1}]
    assert client.get("/api/v1/tags?limit=1").get_json() == [{"name": "space", "count": 2}]


def test_ai_actions(client, monkeypatch, lib):
    mod = fake_service(monkeypatch, "ai")
    disabled = ensure_exc(mod, "AIDisabled")
    err = ensure_exc(mod, "AIError")

    def summarize(session, item):
        item.ai_summary = "Short."
        item.ai_summary_model = "m"
        return "Short."

    monkeypatch.setattr(mod, "summarize_item", summarize, raising=False)
    r = client.post(f"/api/v1/items/{lib['a'][0]}/summarize")
    assert r.status_code == 200
    assert r.get_json()["ai_summary"] == "Short." and r.get_json()["ai_summary_model"] == "m"
    assert "content_html" in r.get_json()

    def tag(session, item):
        from app.models import ItemTag, Tag

        t = Tag(name="robots")
        session.add(t)
        session.flush()
        session.add(ItemTag(item_id=item.id, tag_id=t.id, source="ai"))
        return ["robots"]

    monkeypatch.setattr(mod, "tag_item", tag, raising=False)
    r = client.post(f"/api/v1/items/{lib['a'][0]}/tag")
    assert r.get_json()["tags"] == [{"name": "robots", "source": "ai"}]

    def off(session, item):
        raise disabled("off")

    def boom(session, item):
        raise err("upstream down")

    monkeypatch.setattr(mod, "summarize_item", off, raising=False)
    r = client.post(f"/api/v1/items/{lib['a'][0]}/summarize")
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "ai_disabled"
    monkeypatch.setattr(mod, "tag_item", boom, raising=False)
    r = client.post(f"/api/v1/items/{lib['a'][0]}/tag")
    assert r.status_code == 502 and r.get_json()["error"]["code"] == "ai_error"
    assert client.post("/api/v1/items/9999/tag").status_code == 404


def test_q_treats_like_wildcards_literally(client, lib):
    """Regression: '%' and '_' in q were LIKE wildcards, so q=% matched every item."""
    with session_scope() as s:
        s.get(Item, lib["a"][0]).title = "Save 100% today"
        s.get(Item, lib["a"][1]).title = "snake_case naming"
    assert ids(client.get("/api/v1/items", query_string={"q": "%"})) == [lib["a"][0]]
    assert ids(client.get("/api/v1/items", query_string={"q": "100%"})) == [lib["a"][0]]
    assert ids(client.get("/api/v1/items", query_string={"q": "_"})) == [lib["a"][1]]
    assert ids(client.get("/api/v1/items", query_string={"q": "e_c"})) == [lib["a"][1]]
    assert ids(client.get("/api/v1/items", query_string={"q": "\\"})) == []
    tag_item(lib["a"][2], "c-plus")
    assert client.get("/api/v1/tags", query_string={"q": "_"}).get_json() == []


def test_patch_item_state_created_concurrently_is_not_a_500(client, lib, monkeypatch):
    """Regression: two concurrent PATCHes of an item without an ItemState row both INSERTed it;
    the loser failed with a UNIQUE constraint 500. Simulate losing that race deterministically:
    the request saw no state row, but another request created one before our write."""
    import app.api.items as items_api

    iid = lib["p"][0]
    set_state(1, iid, starred=True, playback_position=42.0)
    real = items_api.get_visible_item

    def stale(session, user_id, item_id):
        item, sub, _st = real(session, user_id, item_id)
        return item, sub, None

    monkeypatch.setattr(items_api, "get_visible_item", stale)
    r = client.patch(f"/api/v1/items/{iid}", json={"read": True})
    assert r.status_code == 200, r.get_json()
    body = r.get_json()
    # the concurrent writer's values survive; ours is applied on top
    assert body["read"] is True and body["starred"] is True and body["playback_position"] == 42.0
    with session_scope() as s:
        st = s.get(ItemState, (1, iid))
        assert st.read is True and st.starred is True


def test_patch_item_creates_state(client, lib):
    iid = lib["a"][0]
    r = client.patch(f"/api/v1/items/{iid}", json={"playback_position": 3.5})
    assert r.status_code == 200
    assert r.get_json()["playback_position"] == 3.5 and r.get_json()["read"] is False
    with session_scope() as s:
        st = s.get(ItemState, (1, iid))
        assert st.playback_position == 3.5 and st.starred is False


def test_search_is_case_and_accent_insensitive(client, lib):
    with session_scope() as s:
        it = s.get(Item, lib["a"][0])
        it.title = "Über das Café in São Paulo"
    for q in ("über", "UBER", "cafe", "CAFÉ", "sao paulo"):
        r = client.get(f"/api/v1/items?q={q}")
        assert r.status_code == 200
        assert lib["a"][0] in ids(r), q


def test_mark_read_returns_changed_ids_for_undo(client, lib):
    set_state(1, lib["a"][0], read=True)
    r = client.post("/api/v1/items/mark-read", json={"subscription_id": lib["s_art"]})
    body = r.get_json()
    assert body["updated"] == 4
    assert sorted(body["item_ids"]) == sorted(lib["a"][1:])
    # Undo exactly those
    r = client.post("/api/v1/items/mark-read", json={"item_ids": body["item_ids"], "read": False})
    assert r.get_json()["updated"] == 4
    unread = ids(client.get(f"/api/v1/items?subscription_id={lib['s_art']}&state=unread"))
    assert sorted(unread) == sorted(lib["a"][1:])


def test_search_matches_article_body_text_not_markup(client, lib):
    with session_scope() as s:
        it = s.get(Item, lib["a"][2])
        it.content_html = '<p class="zebra-class">The <b>quokka</b> is a small marsupial &amp; friendly.</p>'
    assert lib["a"][2] in ids(client.get("/api/v1/items?q=quokka"))
    assert lib["a"][2] in ids(client.get("/api/v1/items?q=marsupial %26 friendly"))
    assert lib["a"][2] not in ids(client.get("/api/v1/items?q=zebra-class"))
