"""Shared helpers for the BE-API tests (no tests in here)."""
from __future__ import annotations

import importlib
import sys
import types
from datetime import datetime, timedelta

from app.db import session_scope
from app.models import Collection, Feed, Item, ItemState, ItemTag, Subscription, Tag, User

BASE = datetime(2026, 11, 1, 12, 0, 0)


def fake_service(monkeypatch, name: str, **attrs):
    """Patch attributes on app.services.<name>; if the real module is missing or broken
    (it's being written concurrently), install a stand-in module instead."""
    import app.services as pkg

    full = f"app.services.{name}"
    try:
        mod = importlib.import_module(full)
    except Exception:  # noqa: BLE001
        mod = types.ModuleType(full)
        monkeypatch.setitem(sys.modules, full, mod)
        monkeypatch.setattr(pkg, name, mod, raising=False)
    for k, v in attrs.items():
        monkeypatch.setattr(mod, k, v, raising=False)
    return mod


def ensure_exc(mod, name: str):
    """Return mod.<name> exception class, creating one on a stand-in module if needed."""
    exc = getattr(mod, name, None)
    if exc is None:
        exc = type(name, (Exception,), {})
        setattr(mod, name, exc)
    return exc


def add_user(name: str) -> int:
    with session_scope() as s:
        u = User(name=name, settings={})
        s.add(u)
        s.flush()
        return u.id


def add_feed(url: str, *, title: str | None = None, kind: str = "article", **kw) -> int:
    with session_scope() as s:
        f = Feed(url=url, title=title, kind=kind, **kw)
        s.add(f)
        s.flush()
        return f.id


def add_items(feed_id: int, n: int, *, start: datetime = BASE, step_minutes: int = 60, **kw) -> list[int]:
    """n items; item k published at start + k*step (so the last one is newest)."""
    ids = []
    with session_scope() as s:
        for k in range(n):
            fields = dict(
                feed_id=feed_id,
                guid=f"{feed_id}-{k}-{kw.get('title', '')}",
                title=kw.get("title") or f"Item {feed_id}/{k}",
                excerpt=kw.get("excerpt", f"excerpt {k}"),
                content_html=kw.get("content_html", f"<p>content {k}</p>"),
                word_count=kw.get("word_count", 460),
                published_at=start + timedelta(minutes=step_minutes * k),
            )
            for extra in ("author", "enclosure_url", "enclosure_type", "duration_seconds", "image_path", "image_remote_url"):
                if extra in kw:
                    fields[extra] = kw[extra]
            it = Item(**fields)
            s.add(it)
            s.flush()
            ids.append(it.id)
    return ids


def subscribe(user_id: int, feed_id: int, *, custom_title: str | None = None, position: int = 0) -> int:
    with session_scope() as s:
        sub = Subscription(user_id=user_id, feed_id=feed_id, custom_title=custom_title, position=position, prefs={})
        s.add(sub)
        s.flush()
        return sub.id


def add_collection(user_id: int, name: str, sub_ids: list[int] = (), position: int = 0) -> int:
    with session_scope() as s:
        c = Collection(user_id=user_id, name=name, position=position)
        c.subscriptions = [s.get(Subscription, i) for i in sub_ids]
        s.add(c)
        s.flush()
        return c.id


def set_state(user_id: int, item_id: int, **kw) -> None:
    with session_scope() as s:
        st = s.get(ItemState, (user_id, item_id))
        if st is None:
            st = ItemState(user_id=user_id, item_id=item_id, read=False, starred=False,
                           playback_position=0.0, playback_completed=False)
            s.add(st)
        for k, v in kw.items():
            setattr(st, k, v)


def tag_item(item_id: int, name: str, source: str = "feed") -> None:
    with session_scope() as s:
        t = s.query(Tag).filter_by(name=name).one_or_none()
        if t is None:
            t = Tag(name=name)
            s.add(t)
            s.flush()
        s.add(ItemTag(item_id=item_id, tag_id=t.id, source=source))
