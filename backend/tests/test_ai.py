"""Tests for BE-AI: app/services/ai.py and app/api/ai.py (provider is faked)."""
from __future__ import annotations

import json
from datetime import timedelta

import pytest
import requests

from app.db import session_scope
from app.models import Collection, Feed, Item, ItemTag, Subscription, Tag, User, utcnow
from app.services import ai
from app.settings import update_system_settings


# --------------------------------------------------------------------------- helpers


def make_response(status=200, body=None, text=None, headers=None):
    r = requests.Response()
    r.status_code = status
    if body is not None:
        r._content = json.dumps(body).encode()
        r.headers["Content-Type"] = "application/json"
    else:
        r._content = (text or "").encode()
    for k, v in (headers or {}).items():
        r.headers[k] = v
    return r


def completion(content, model="test/model"):
    return make_response(200, {"model": model, "choices": [{"message": {"role": "assistant", "content": content}}]})


class FakeProvider:
    """Replaces requests.post; returns queued responses (or a default) and records calls."""

    def __init__(self):
        self.calls = []
        self.queue = []
        self.default = None

    def push(self, *responses):
        self.queue.extend(responses)

    def __call__(self, url, headers=None, json=None, timeout=None, **kw):
        self.calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        if self.queue:
            r = self.queue.pop(0)
        elif self.default is not None:
            r = self.default
        else:
            raise AssertionError("unexpected provider call")
        if isinstance(r, Exception):
            raise r
        return r(json) if callable(r) else r

    def user_prompt(self, i=-1):
        return self.calls[i]["json"]["messages"][-1]["content"]


@pytest.fixture()
def provider(monkeypatch):
    fake = FakeProvider()
    monkeypatch.setattr(ai.requests, "post", fake)
    monkeypatch.setattr(ai, "_sleep", lambda s: None)
    monkeypatch.setattr(ai, "_submit", lambda fn, *args: fn(*args))  # run background work inline
    with ai._lock:
        ai._state.update(last_error=None, processed=0, errors=0, queued=0)
        ai._inflight.clear()
    return fake


def set_settings(**kw):
    with session_scope() as s:
        update_system_settings(s, kw)


@pytest.fixture()
def ai_on(app, provider):
    set_settings(
        ai_enabled=True,
        ai_base_url="https://openrouter.example/api/v1/",
        ai_api_key="sk-secret-key-1234",
        ai_model="test/model",
        ai_auto_tag=True,
        ai_auto_summarize=False,
        ai_max_tags_per_item=3,
    )
    return provider


def make_feed(s, title="Space Weekly", kind="article", url=None, description="All about space."):
    f = Feed(url=url or f"https://example.com/{title.replace(' ', '-').lower()}.xml", title=title, kind=kind,
             description=description, site_url="https://example.com")
    s.add(f)
    s.flush()
    return f


def make_item(s, feed, title="Rocket launch", html=None, **kw):
    it = Item(
        feed_id=feed.id,
        guid=f"{feed.id}-{title}-{kw.pop('n', 0)}",
        title=title,
        content_html=html
        if html is not None
        else "<p>NASA launched a <b>new rocket</b> today carrying a satellite to orbit.</p>"
        "<script>evil()</script><p>The mission will study the sun for three years &amp; more.</p>",
        **kw,
    )
    s.add(it)
    s.flush()
    return it


def user1(s):
    return s.query(User).order_by(User.id).first()


# --------------------------------------------------------------------------- chat / provider


def test_chat_sends_openai_compatible_request(app, ai_on):
    ai_on.push(completion("hello"))
    with session_scope() as s:
        out = ai.chat(s, [{"role": "user", "content": "hi"}], json_mode=True, max_tokens=50)
    assert out == "hello"
    call = ai_on.calls[0]
    assert call["url"] == "https://openrouter.example/api/v1/chat/completions"
    assert call["headers"]["Authorization"] == "Bearer sk-secret-key-1234"
    assert call["headers"]["X-Title"] == "BloomScroll"
    assert call["headers"]["Content-Type"] == "application/json"
    assert call["json"]["model"] == "test/model"
    assert call["json"]["max_tokens"] == 50
    assert call["json"]["response_format"] == {"type": "json_object"}
    assert "temperature" in call["json"]
    assert call["timeout"] == 30


def test_chat_retries_once_on_429_then_succeeds(app, ai_on):
    ai_on.push(make_response(429, {"error": {"message": "slow down"}}, headers={"Retry-After": "1"}), completion("ok"))
    with session_scope() as s:
        assert ai.chat(s, [{"role": "user", "content": "x"}]) == "ok"
    assert len(ai_on.calls) == 2


def test_chat_500_twice_raises_helpful_error(app, ai_on):
    ai_on.default = make_response(500, {"error": {"message": "upstream exploded"}})
    with session_scope() as s:
        with pytest.raises(ai.AIError) as ei:
            ai.chat(s, [{"role": "user", "content": "x"}])
    assert "500" in str(ei.value) and "upstream exploded" in str(ei.value)
    assert len(ai_on.calls) == 2  # one retry only
    with session_scope() as s:
        assert "upstream exploded" in ai.ai_status(s)["last_error"]


def test_chat_401_no_retry(app, ai_on):
    ai_on.push(make_response(401, {"error": {"message": "invalid key"}}))
    with session_scope() as s:
        with pytest.raises(ai.AIError, match="401.*invalid key"):
            ai.chat(s, [{"role": "user", "content": "x"}])
    assert len(ai_on.calls) == 1


def test_chat_drops_response_format_on_400(app, ai_on):
    ai_on.push(make_response(400, {"error": {"message": "response_format not supported"}}), completion('{"a":1}'))
    with session_scope() as s:
        assert ai.chat(s, [{"role": "user", "content": "x"}], json_mode=True) == '{"a":1}'
    assert "response_format" not in ai_on.calls[1]["json"]


def test_chat_disabled_and_unconfigured(app, provider):
    with session_scope() as s:
        with pytest.raises(ai.AIDisabled):
            ai.chat(s, [{"role": "user", "content": "x"}])
    set_settings(ai_enabled=True, ai_api_key="", ai_base_url="https://openrouter.ai/api/v1")
    with session_scope() as s:
        assert not ai.ai_enabled(s)
        with pytest.raises(ai.AIDisabled, match="API key"):
            ai.chat(s, [{"role": "user", "content": "x"}])
    assert provider.calls == []


def test_keyless_localhost_allowed(app, provider):
    set_settings(ai_enabled=True, ai_api_key="", ai_base_url="http://localhost:11434/v1", ai_model="llama3")
    provider.push(completion("ok"))
    with session_scope() as s:
        assert ai.ai_enabled(s)
        assert ai.chat(s, [{"role": "user", "content": "x"}]) == "ok"
    assert "Authorization" not in provider.calls[0]["headers"]


@pytest.mark.parametrize(
    "text,expected",
    [
        ('{"tags": []}', {"tags": []}),
        ('```json\n{"a": 1}\n```', {"a": 1}),
        ('Sure! Here you go:\n```\n{"a": [1, 2]}\n```\nHope it helps', {"a": [1, 2]}),
        ('Here is the JSON: {"a": {"b": "}"}} trailing', {"a": {"b": "}"}}),
        ('[{"name": "x"}]', [{"name": "x"}]),
    ],
)
def test_extract_json(text, expected):
    assert ai.extract_json(text) == expected


def test_extract_json_malformed():
    with pytest.raises(ai.AIError):
        ai.extract_json("I could not decide {tags: maybe")


# --------------------------------------------------------------------------- tagging


def test_tag_item_stores_ai_tags_and_reuses_vocabulary(app, ai_on):
    with session_scope() as s:
        f = make_feed(s)
        # existing vocabulary
        for n, name in enumerate(["space", "space", "politics"]):
            it = make_item(s, f, title=f"old {n}")
            tag = s.query(Tag).filter_by(name=name).first() or Tag(name=name)
            s.add(tag)
            s.flush()
            s.add(ItemTag(item_id=it.id, tag_id=tag.id, source="feed"))
        target = make_item(s, f, title="Rocket launch")
        tid = target.id

    ai_on.push(completion(
        'Here are the tags:\n```json\n{"tags": [{"name": "Space", "confidence": 0.95}, '
        '{"name": "NASA Missions", "confidence": 0.8}, {"name": "rockets", "confidence": 0.2}, '
        '{"name": "solar physics", "confidence": 0.6}, {"name": "extra", "confidence": 0.5}]}\n```'
    ))
    with session_scope() as s:
        item = s.get(Item, tid)
        tags = ai.tag_item(s, item)
        assert sorted(t.tag.name for t in item.tags) == sorted(tags)  # same-session view is fresh
    assert tags == ["space", "nasa-missions", "solar-physics"]  # max 3, low confidence dropped
    prompt = ai_on.user_prompt()
    assert "space, politics" in prompt  # vocabulary, most used first
    assert "Space Weekly" in prompt and "Rocket launch" in prompt
    assert "evil()" not in prompt and "<p>" not in prompt and "three years & more" in prompt

    with session_scope() as s:
        item = s.get(Item, tid)
        assert item.ai_tags_status == "done"
        rows = {it.tag.name: it for it in item.tags}
        assert set(rows) == {"space", "nasa-missions", "solar-physics"}
        assert all(r.source == "ai" for r in rows.values())
        assert rows["space"].confidence == pytest.approx(0.95)
        assert s.query(Tag).filter_by(name="space").count() == 1  # reused, not duplicated


def test_retag_replaces_old_ai_tags(app, ai_on):
    with session_scope() as s:
        tid = make_item(s, make_feed(s)).id
    ai_on.push(completion('{"tags": [{"name": "a", "confidence": 0.9}]}'),
               completion('{"tags": [{"name": "b", "confidence": 0.9}]}'))
    for _ in range(2):
        with session_scope() as s:
            ai.tag_item(s, s.get(Item, tid))
    with session_scope() as s:
        assert [t.tag.name for t in s.get(Item, tid).tags] == ["b"]


def test_tag_item_malformed_json_sets_error(app, ai_on):
    with session_scope() as s:
        tid = make_item(s, make_feed(s)).id
    ai_on.push(completion("tags: space, nasa (sorry, no json)"))
    with session_scope() as s:
        item = s.get(Item, tid)
        with pytest.raises(ai.AIError):
            ai.tag_item(s, item)
        assert item.ai_tags_status == "error"


# --------------------------------------------------------------------------- summaries


def test_summarize_item(app, ai_on):
    with session_scope() as s:
        tid = make_item(s, make_feed(s)).id
    ai_on.push(completion("Summary: NASA launched a rocket carrying a solar satellite. It will study the sun."))
    with session_scope() as s:
        out = ai.summarize_item(s, s.get(Item, tid))
    assert out == "NASA launched a rocket carrying a solar satellite. It will study the sun."
    assert "Article" in ai_on.user_prompt()
    with session_scope() as s:
        item = s.get(Item, tid)
        assert item.ai_summary == out
        assert item.ai_summary_model == "test/model"
        assert item.ai_summary_status == "done"
        assert item.ai_summary_at is not None


def test_summarize_podcast_uses_show_notes(app, ai_on):
    with session_scope() as s:
        f = make_feed(s, title="The Pod", kind="podcast")
        tid = make_item(s, f, title="Ep 1", html="<p>" + "In this episode we discuss gardening and compost. " * 3 + "</p>",
                        enclosure_url="https://x/ep1.mp3", enclosure_type="audio/mpeg").id
    ai_on.push(completion("The hosts discuss gardening and composting."))
    with session_scope() as s:
        ai.summarize_item(s, s.get(Item, tid))
    assert "Podcast episode" in ai_on.user_prompt() and "Show notes" in ai_on.user_prompt()


def test_summarize_skips_empty_content(app, ai_on):
    with session_scope() as s:
        tid = make_item(s, make_feed(s), html="<p>hi</p>").id
    with session_scope() as s:
        assert ai.summarize_item(s, s.get(Item, tid)) == ""
        assert s.get(Item, tid).ai_summary_status == "skipped"
    assert ai_on.calls == []


# --------------------------------------------------------------------------- collections


def _library(s):
    u = user1(s)
    tech = Collection(user_id=u.id, name="Tech", position=0)
    sci = Collection(user_id=u.id, name="Science", position=1)
    s.add_all([tech, sci])
    feeds = [make_feed(s, title=t) for t in ("Ars Technica", "Space Weekly", "Comedy Bang", "Hacker News")]
    subs = [Subscription(user_id=u.id, feed_id=f.id) for f in feeds]
    s.add_all(subs)
    s.flush()
    tech.subscriptions.append(subs[0])
    s.flush()
    return u, tech, sci, subs


def test_suggest_collections_maps_existing_case_insensitively(app, ai_on):
    with session_scope() as s:
        u, tech, sci, subs = _library(s)
        make_item(s, subs[1].feed, title="Mars rover finds water")
        ids = (u.id, tech.id, sci.id, subs[1].id)
    ai_on.push(completion(json.dumps({"suggestions": [
        {"name": "science", "confidence": 0.9},
        {"name": "Astronomy", "confidence": 0.7},
        {"name": "TECH", "confidence": 0.5},
        {"name": "Science", "confidence": 0.4},
        {"name": "Misc", "confidence": 0.3},
    ]})))
    with session_scope() as s:
        out = ai.suggest_collections(s, s.get(User, ids[0]), s.get(Subscription, ids[3]))
    assert out == [
        {"collection_id": ids[2], "name": "Science", "confidence": 0.9},
        {"collection_id": None, "name": "Astronomy", "confidence": 0.7},
        {"collection_id": ids[1], "name": "Tech", "confidence": 0.5},
    ]
    prompt = ai_on.user_prompt()
    assert "Tech: Ars Technica" in prompt and "Mars rover finds water" in prompt


def test_organize_preview_and_apply(app, ai_on):
    with session_scope() as s:
        u, tech, sci, subs = _library(s)
        uid, tech_id, sci_id = u.id, tech.id, sci.id
        sid = [x.id for x in subs]

    def reply(_body):
        return completion(json.dumps({"assignments": [
            {"subscription_id": sid[0], "collections": ["tech"]},
            {"subscription_id": sid[1], "collections": ["Science", "Space"]},
            {"subscription_id": sid[2], "collections": ["Comedy"]},
            {"subscription_id": sid[3], "collections": ["Tech", "space"]},
            {"subscription_id": 99999, "collections": ["Bogus"]},
        ]}))

    ai_on.default = reply
    with session_scope() as s:
        preview = ai.organize(s, s.get(User, uid), apply=False)
    by_sub = {p["subscription_id"]: p for p in preview}
    assert by_sub[sid[1]] == {"subscription_id": sid[1], "collection_ids": [sci_id], "new_collections": ["Space"]}
    assert by_sub[sid[3]]["new_collections"] == ["Space"]
    assert 99999 not in by_sub
    with session_scope() as s:
        assert s.query(Collection).count() == 2  # preview does not write

    for _ in range(2):  # applying twice must not duplicate collections or memberships
        with session_scope() as s:
            applied = ai.organize(s, s.get(User, uid), apply=True)
    with session_scope() as s:
        names = sorted(c.name for c in s.query(Collection).filter_by(user_id=uid))
        assert names == ["Comedy", "Science", "Space", "Tech"]
        space = s.query(Collection).filter_by(name="Space").one()
        assert sorted(x.id for x in space.subscriptions) == sorted([sid[1], sid[3]])
        tech = s.get(Collection, tech_id)
        assert sorted(x.id for x in tech.subscriptions) == sorted([sid[0], sid[3]])
        sub1 = s.get(Subscription, sid[1])
        assert sorted(c.name for c in sub1.collections) == ["Science", "Space"]
        assert len(s.execute(__import__("sqlalchemy").text("select * from subscription_collections")).all()) == 6
        applied_by = {p["subscription_id"]: p for p in applied}
        assert space.id in applied_by[sid[1]]["collection_ids"]


def test_organize_keeps_existing_memberships(app, ai_on):
    with session_scope() as s:
        u, tech, sci, subs = _library(s)
        uid, tech_id, s0 = u.id, tech.id, subs[0].id
    ai_on.default = completion(json.dumps({"assignments": [{"subscription_id": s0, "collections": ["Science"]}]}))
    with session_scope() as s:
        ai.organize(s, s.get(User, uid), apply=True)
    with session_scope() as s:
        assert sorted(c.name for c in s.get(Subscription, s0).collections) == ["Science", "Tech"]


def test_organize_chunks(app, ai_on, monkeypatch):
    monkeypatch.setattr(ai, "ORGANIZE_CHUNK", 2)
    with session_scope() as s:
        u, *_ = _library(s)
        uid = u.id
    ai_on.default = completion('{"assignments": []}')
    with session_scope() as s:
        out = ai.organize(s, s.get(User, uid))
    assert len(ai_on.calls) == 2 and len(out) == 4


# --------------------------------------------------------------------------- background


def test_on_new_items_noop_when_disabled(app, provider):
    with session_scope() as s:
        tid = make_item(s, make_feed(s)).id
    ai.on_new_items([tid])
    with session_scope() as s:
        assert s.get(Item, tid).ai_tags_status is None
    assert provider.calls == []


def test_on_new_items_never_raises(app, provider):
    ai.on_new_items(["not-an-id"])  # bad input swallowed
    ai.on_new_items([])


def test_on_new_items_tags_and_summarizes(app, ai_on):
    set_settings(ai_auto_summarize=True)
    with session_scope() as s:
        tid = make_item(s, make_feed(s)).id

    def reply(body):
        if "tags" in body["messages"][0]["content"]:
            return completion('{"tags": [{"name": "space", "confidence": 0.9}]}')
        return completion("A rocket launched.")

    ai_on.default = reply
    ai.on_new_items([tid])
    with session_scope() as s:
        item = s.get(Item, tid)
        assert item.ai_tags_status == "done"
        assert item.ai_summary == "A rocket launched."
        assert [t.tag.name for t in item.tags] == ["space"]


def test_on_new_items_marks_error_on_provider_failure(app, ai_on):
    with session_scope() as s:
        tid = make_item(s, make_feed(s)).id
    ai_on.default = make_response(503, {"error": {"message": "overloaded"}})
    ai.on_new_items([tid])
    with session_scope() as s:
        assert s.get(Item, tid).ai_tags_status == "error"
        assert "overloaded" in ai.ai_status(s)["last_error"]


def test_on_new_items_marks_pending_before_work(app, ai_on, monkeypatch):
    queued = []
    monkeypatch.setattr(ai, "_submit", lambda fn, *args: queued.append(args))
    with session_scope() as s:
        tid = make_item(s, make_feed(s)).id
    ai.on_new_items([tid])
    assert queued == [([tid],)]
    with session_scope() as s:
        assert s.get(Item, tid).ai_tags_status == "pending"
        st = ai.ai_status(s)
        assert st["pending_tagging"] == 1 and st["pending_summaries"] == 0


def test_queue_tag_backlog_recent_untagged_newest_first(app, ai_on, monkeypatch):
    queued = []
    monkeypatch.setattr(ai, "_submit", lambda fn, *args: queued.append(args[0]))
    now = utcnow()
    with session_scope() as s:
        f = make_feed(s)
        old = make_item(s, f, title="old", published_at=now - timedelta(days=10), created_at=now - timedelta(days=10)).id
        a = make_item(s, f, title="a", published_at=now - timedelta(days=2)).id
        b = make_item(s, f, title="b", published_at=now - timedelta(hours=1)).id
        done = make_item(s, f, title="done", published_at=now, ai_tags_status="done").id
    assert ai.queue_tag_backlog(10) == 2
    assert queued == [[b, a]]
    assert old and done


# --------------------------------------------------------------------------- endpoints


def test_status_endpoint_masks_nothing_sensitive(app, client, ai_on):
    r = client.get("/api/v1/ai/status")
    assert r.status_code == 200
    data = r.get_json()
    assert set(data) == {"enabled", "base_url", "model", "configured", "pending_tagging", "pending_summaries", "last_error"}
    assert data["enabled"] is True and data["configured"] is True
    assert data["model"] == "test/model"
    assert "sk-secret" not in r.get_data(as_text=True)


def test_status_endpoint_disabled(app, client, provider):
    data = client.get("/api/v1/ai/status").get_json()
    assert data["enabled"] is False
    assert data["pending_tagging"] == 0 and data["last_error"] is None


def test_endpoints_disabled_return_409(app, client, provider):
    for path in ("/api/v1/ai/tag-backlog", "/api/v1/ai/organize"):
        r = client.post(path, json={})
        assert r.status_code == 409, path
        assert r.get_json()["error"]["code"] == "ai_disabled"


def test_ai_test_endpoint_ok_with_overrides_even_when_disabled(app, client, provider):
    provider.push(completion("ok"))
    r = client.post("/api/v1/ai/test", json={"base_url": "https://other.example/v1", "api_key": "sk-new", "model": "m/x"})
    data = r.get_json()
    assert r.status_code == 200
    assert data["ok"] is True and data["model"] == "m/x" and isinstance(data["latency_ms"], int)
    call = provider.calls[0]
    assert call["url"] == "https://other.example/v1/chat/completions"
    assert call["headers"]["Authorization"] == "Bearer sk-new"
    assert "ok" in call["json"]["messages"][0]["content"].lower()


def test_ai_test_endpoint_masked_key_uses_saved(app, client, ai_on):
    ai_on.push(completion("ok"))
    r = client.post("/api/v1/ai/test", json={"api_key": "••••1234"})
    assert r.get_json()["ok"] is True
    assert ai_on.calls[0]["headers"]["Authorization"] == "Bearer sk-secret-key-1234"


def test_ai_test_endpoint_failure_returns_ok_false(app, client, ai_on):
    ai_on.default = make_response(401, {"error": {"message": "No auth credentials found"}})
    r = client.post("/api/v1/ai/test", json={})
    data = r.get_json()
    assert r.status_code == 200
    assert data["ok"] is False and "401" in data["message"] and "No auth credentials" in data["message"]
    assert client.get("/api/v1/ai/status").get_json()["last_error"] is None  # test doesn't pollute status


def test_ai_test_endpoint_unconfigured(app, client, provider):
    set_settings(ai_api_key="")
    data = client.post("/api/v1/ai/test", json={}).get_json()
    assert data["ok"] is False and "key" in data["message"].lower()
    assert provider.calls == []


def test_tag_backlog_endpoint(app, client, ai_on):
    with session_scope() as s:
        f = make_feed(s)
        make_item(s, f, title="one")
        make_item(s, f, title="two")
    ai_on.default = completion('{"tags": [{"name": "space", "confidence": 0.9}]}')
    r = client.post("/api/v1/ai/tag-backlog", json={"limit": 5})
    assert r.status_code == 200 and r.get_json() == {"queued": 2}
    with session_scope() as s:
        assert {i.ai_tags_status for i in s.query(Item)} == {"done"}


def test_organize_endpoint(app, client, ai_on):
    with session_scope() as s:
        u, tech, sci, subs = _library(s)
        sid = subs[2].id
    ai_on.default = completion(json.dumps({"assignments": [{"subscription_id": sid, "collections": ["Comedy"]}]}))
    r = client.post("/api/v1/ai/organize", json={"apply": True})
    assert r.status_code == 200
    data = r.get_json()
    assert data["applied"] is True
    entry = next(x for x in data["suggestions"] if x["subscription_id"] == sid)
    assert entry["new_collections"] == ["Comedy"] and len(entry["collection_ids"]) == 1
    with session_scope() as s:
        assert s.query(Collection).filter_by(name="Comedy").count() == 1


def test_organize_endpoint_provider_error_502(app, client, ai_on):
    with session_scope() as s:
        _library(s)
    ai_on.default = make_response(500, text="boom")
    r = client.post("/api/v1/ai/organize", json={})
    assert r.status_code == 502 and r.get_json()["error"]["code"] == "ai_error"


def test_on_new_items_real_background_thread(app, ai_on, monkeypatch):
    monkeypatch.setattr(ai, "_submit", lambda fn, *args: ai._get_executor().submit(fn, *args))
    with session_scope() as s:
        tid = make_item(s, make_feed(s)).id
    ai_on.default = completion('{"tags": [{"name": "space", "confidence": 0.9}]}')
    ai.on_new_items([tid])
    ai._get_executor().submit(lambda: None).result(timeout=10)  # single worker: drains the queue
    with session_scope() as s:
        assert s.get(Item, tid).ai_tags_status == "done"
    assert not ai._inflight


def test_tag_item_uses_tags_service_when_available(app, ai_on, monkeypatch):
    import sys
    import types

    calls = []

    def attach_tags(session, item, names, source, confidence=None):
        calls.append((list(names), source, confidence))
        for n in names:
            tag = session.query(Tag).filter_by(name=n).first() or Tag(name=n)
            session.add(tag)
            session.flush()
            session.add(ItemTag(item_id=item.id, tag_id=tag.id, source=source, confidence=confidence))
        session.flush()
        return list(names)

    fake = types.ModuleType("app.services.tags")
    fake.attach_tags = attach_tags
    monkeypatch.setitem(sys.modules, "app.services.tags", fake)
    monkeypatch.setattr(ai, "_attach_fallback", lambda *a, **k: pytest.fail("fallback used"))
    with session_scope() as s:
        tid = make_item(s, make_feed(s)).id
    ai_on.push(completion('{"tags": [{"name": "space", "confidence": 0.9}, {"name": "nasa", "confidence": 0.7}]}'))
    with session_scope() as s:
        item = s.get(Item, tid)
        assert ai.tag_item(s, item) == ["space", "nasa"]
        assert sorted(t.tag.name for t in item.tags) == ["nasa", "space"]
    assert calls == [(["space"], "ai", 0.9), (["nasa"], "ai", 0.7)]


def test_background_summary_runs_even_if_tagging_fails(app, ai_on):
    set_settings(ai_auto_summarize=True)
    with session_scope() as s:
        tid = make_item(s, make_feed(s)).id

    def reply(body):
        if "tags" in body["messages"][0]["content"]:
            return completion("no json here")
        return completion("A rocket launched.")

    ai_on.default = reply
    ai.on_new_items([tid])
    with session_scope() as s:
        item = s.get(Item, tid)
        assert item.ai_tags_status == "error" and item.ai_summary_status == "done"


def test_background_worker_releases_write_lock_before_next_provider_call(app, ai_on):
    """Regression: after tagging flushed its writes, the summary call ran inside the same open
    write transaction, so SQLite's write lock was held for the whole (slow) provider call and
    every other writer (fetcher, PATCH /items) blocked or failed with 'database is locked'."""
    import sqlite3

    set_settings(ai_auto_summarize=True)
    with session_scope() as s:
        tid = make_item(s, make_feed(s)).id
    db_path = app.config["DATABASE_URL"].replace("sqlite:///", "")
    lock_free = []

    def reply(body):
        if "tags" in body["messages"][0]["content"]:
            return completion('{"tags": [{"name": "space", "confidence": 0.9}]}')
        con = sqlite3.connect(db_path, timeout=0.2)
        try:
            con.execute("BEGIN IMMEDIATE")  # needs the write lock
            con.execute("ROLLBACK")
            lock_free.append(True)
        except sqlite3.OperationalError:
            lock_free.append(False)
        finally:
            con.close()
        return completion("A rocket launched.")

    ai_on.default = reply
    ai.on_new_items([tid])
    assert lock_free == [True]
    with session_scope() as s:
        item = s.get(Item, tid)
        assert item.ai_tags_status == "done" and item.ai_summary == "A rocket launched."


def test_resume_pending_requeues_after_restart(app, ai_on):
    """Regression: items left 'pending' by a previous process (in-memory queue lost on restart)
    stayed pending forever. resume_pending (run at startup) re-queues them."""
    with session_scope() as s:
        tid = make_item(s, make_feed(s), ai_tags_status="pending").id
    ai_on.default = completion('{"tags": [{"name": "space", "confidence": 0.9}]}')
    assert ai.resume_pending() == 1
    with session_scope() as s:
        assert s.get(Item, tid).ai_tags_status == "done"
        assert ai.ai_status(s)["pending_tagging"] == 0


def test_resume_pending_clears_marker_when_ai_disabled(app, provider):
    with session_scope() as s:
        tid = make_item(s, make_feed(s), ai_tags_status="pending", ai_summary_status="pending").id
    assert ai.resume_pending() == 0
    with session_scope() as s:
        it = s.get(Item, tid)
        assert it.ai_tags_status is None and it.ai_summary_status is None
    assert provider.calls == []


def test_html_error_page_message_is_plain_text(app, ai_on):
    page = ("<!DOCTYPE html><html><head><style>:root{color-scheme:light dark}</style><title>Error</title></head>"
            "<body><h1>Error response</h1><p>Error code: 501</p></body></html>")
    ai_on.push(make_response(404, text=page))
    with session_scope() as s, pytest.raises(ai.AIError) as exc:
        ai.chat(s, [{"role": "user", "content": "hi"}])
    msg = str(exc.value)
    assert "<" not in msg and "color-scheme" not in msg and "Error code: 501" in msg
