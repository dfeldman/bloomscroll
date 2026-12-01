from datetime import datetime

from test_api_helpers import add_feed, add_items, fake_service

from app.db import session_scope
from app.models import Setting


def test_health(client):
    assert client.get("/api/v1/system/health").get_json() == {"ok": True}


def test_status(client, monkeypatch):
    fake_service(monkeypatch, "scheduler", scheduler_status=lambda: {
        "running": True, "last_refresh_at": datetime(2026, 11, 30, 18, 4), "last_expiry_at": None,
        "next_refresh_at": datetime(2026, 11, 30, 18, 5)})
    add_items(add_feed("https://s.example/f"), 3)
    j = client.get("/api/v1/system/status").get_json()
    assert j["version"] == "1.0.0" and j["scheduler_running"] is True
    assert j["feeds_total"] == 1 and j["items_total"] == 3 and j["users_total"] == 1
    assert j["last_refresh_at"] == "2026-11-30T18:04:00Z" and j["last_expiry_at"] is None
    assert j["db_bytes"] > 0 and j["media_bytes"] >= 0


def test_settings_masking_and_patch(client):
    j = client.get("/api/v1/system/settings").get_json()
    assert j["ai_api_key"] == "" and j["retention_days"] == 30

    j = client.patch("/api/v1/system/settings", json={"ai_api_key": "sk-secret-abcd", "retention_days": 7}).get_json()
    assert j["ai_api_key"] == "••••abcd" and j["retention_days"] == 7
    with session_scope() as s:
        assert s.get(Setting, "ai_api_key").value == "sk-secret-abcd"

    # echoing the masked value keeps the stored key
    j = client.patch("/api/v1/system/settings", json={"ai_api_key": "••••abcd", "ai_enabled": True}).get_json()
    assert j["ai_enabled"] is True
    with session_scope() as s:
        assert s.get(Setting, "ai_api_key").value == "sk-secret-abcd"

    r = client.patch("/api/v1/system/settings", json={"nope": 1})
    assert r.status_code == 400 and r.get_json()["error"]["code"] == "bad_request"
    assert client.patch("/api/v1/system/settings", json={"retention_days": "x"}).status_code == 400
    assert client.patch("/api/v1/system/settings", json={"ai_enabled": 1}).status_code == 400

    j = client.patch("/api/v1/system/settings", json={"ai_api_key": ""}).get_json()
    assert j["ai_api_key"] == ""


def test_refresh_all_and_expire(client, monkeypatch):
    seen = {}

    def refresh_feeds_async(ids=None):
        seen["ids"] = ids
        return 5

    fake_service(monkeypatch, "fetcher", refresh_feeds_async=refresh_feeds_async)
    fake_service(monkeypatch, "expiry", expire_items=lambda session: 3)
    assert client.post("/api/v1/system/refresh-all").get_json() == {"queued": 5}
    assert seen["ids"] is None
    assert client.post("/api/v1/system/expire").get_json() == {"deleted": 3}


def test_settings_reject_zero_where_meaningless(client):
    for key in ("default_fetch_interval_minutes", "max_concurrent_fetches", "ai_max_tags_per_item"):
        r = client.patch("/api/v1/system/settings", json={key: 0})
        assert r.status_code == 400, key
        assert r.get_json()["error"]["code"] == "bad_request"
    r = client.patch("/api/v1/system/settings", json={"retention_days": 0, "min_items_per_feed": 0})
    assert r.status_code == 200
    assert r.get_json()["retention_days"] == 0 and r.get_json()["min_items_per_feed"] == 0
