from test_api_helpers import add_feed, add_items, add_user, set_state, subscribe


def _setup():
    f1 = add_feed("https://a.example/feed", title="A")
    f2 = add_feed("https://b.example/feed", title="B")
    s1 = subscribe(1, f1)
    s2 = subscribe(1, f2)
    i1 = add_items(f1, 3)
    add_items(f2, 2)
    set_state(1, i1[0], read=True)
    return s1, s2


def test_collection_crud_and_many_to_many(client):
    s1, s2 = _setup()
    r = client.post("/api/v1/collections", json={"name": "Tech", "color": "#5B7CFA", "icon": "cpu",
                                                  "subscription_ids": [s1, s2]})
    assert r.status_code == 201
    tech = r.get_json()
    assert set(tech) == {"id", "name", "color", "icon", "description", "position",
                         "subscription_ids", "unread_count", "created_at"}
    assert tech["subscription_ids"] == sorted([s1, s2])
    assert tech["unread_count"] == 4  # 2 unread in A + 2 in B
    assert tech["color"] == "#5b7cfa"
    assert tech["position"] == 0

    news = client.post("/api/v1/collections", json={"name": "News", "subscription_ids": [s1]}).get_json()
    assert news["position"] == 1 and news["unread_count"] == 2

    # s1 is in both collections
    sub = client.get(f"/api/v1/subscriptions/{s1}").get_json()
    assert sub["collection_ids"] == sorted([tech["id"], news["id"]])

    assert client.post("/api/v1/collections", json={"name": "tech"}).status_code == 409
    assert client.post("/api/v1/collections", json={}).status_code == 400
    assert client.post("/api/v1/collections", json={"name": "X", "subscription_ids": [999]}).status_code == 400

    # PATCH replaces membership
    r = client.patch(f"/api/v1/collections/{tech['id']}", json={"subscription_ids": [s2], "description": "d"})
    assert r.get_json()["subscription_ids"] == [s2]
    assert r.get_json()["description"] == "d"
    assert r.get_json()["unread_count"] == 2

    # add / remove member
    r = client.post(f"/api/v1/collections/{tech['id']}/subscriptions", json={"subscription_ids": [s1, s2]})
    assert r.get_json()["subscription_ids"] == sorted([s1, s2])
    r = client.delete(f"/api/v1/collections/{tech['id']}/subscriptions/{s2}")
    assert r.get_json()["subscription_ids"] == [s1]

    # delete keeps subscriptions
    assert client.delete(f"/api/v1/collections/{news['id']}").status_code == 204
    assert client.get(f"/api/v1/subscriptions/{s1}").get_json()["collection_ids"] == [tech["id"]]
    assert len(client.get("/api/v1/subscriptions").get_json()) == 2
    assert client.delete(f"/api/v1/collections/{news['id']}").status_code == 404


def test_reorder_and_list_order(client):
    ids = [client.post("/api/v1/collections", json={"name": n}).get_json()["id"] for n in ("a", "b", "c")]
    r = client.post("/api/v1/collections/reorder", json={"ids": [ids[2], ids[0]]})
    assert r.status_code == 200
    assert [c["id"] for c in r.get_json()] == [ids[2], ids[0], ids[1]]
    assert [c["position"] for c in r.get_json()] == [0, 1, 2]
    assert [c["id"] for c in client.get("/api/v1/collections").get_json()] == [ids[2], ids[0], ids[1]]
    assert client.post("/api/v1/collections/reorder", json={"ids": [12345]}).status_code == 400


def test_collections_are_private_per_user(client):
    bob = add_user("Bob")
    s1, _ = _setup()
    cid = client.post("/api/v1/collections", json={"name": "Mine", "subscription_ids": [s1]}).get_json()["id"]
    h = {"X-User-Id": str(bob)}
    assert client.get("/api/v1/collections", headers=h).get_json() == []
    assert client.patch(f"/api/v1/collections/{cid}", json={"name": "x"}, headers=h).status_code == 404
    # bob cannot add my subscription to his collection
    bc = client.post("/api/v1/collections", json={"name": "Bobs"}, headers=h).get_json()["id"]
    r = client.post(f"/api/v1/collections/{bc}/subscriptions", json={"subscription_ids": [s1]}, headers=h)
    assert r.status_code == 400
