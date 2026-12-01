"""Shared test helpers for the BE-FETCH tests (no tests in here).

`FakeWeb` replaces `requests.get` with a route table so no real network is used.
"""
from __future__ import annotations

import io
from pathlib import Path

import pytest
import requests

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def png_bytes(color=(200, 40, 40), size=(120, 90), mode="RGB") -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new(mode, size, color).save(buf, "PNG")
    return buf.getvalue()


class FakeResponse:
    def __init__(self, url, status=200, body=b"", headers=None):
        self.url = url
        self.status_code = status
        self._body = body if isinstance(body, bytes) else body.encode("utf-8")
        self.headers = requests.structures.CaseInsensitiveDict(headers or {})
        self.content = self._body

    def iter_content(self, chunk_size=1024):
        for i in range(0, len(self._body), chunk_size):
            yield self._body[i:i + chunk_size]

    def close(self):
        pass


class FakeWeb:
    """route(url, body, status=200, headers=None) or route(url, callable(url, headers) -> FakeResponse)."""

    def __init__(self):
        self.routes: dict[str, object] = {}
        self.calls: list[tuple[str, dict]] = []

    def route(self, url, body=b"", status=200, headers=None, content_type=None):
        if callable(body):
            self.routes[url] = body
            return
        h = dict(headers or {})
        if content_type:
            h["Content-Type"] = content_type
        self.routes[url] = (status, body, h)

    def feed(self, url, fixture, **kw):
        self.route(url, fixture_bytes(fixture), content_type="application/rss+xml; charset=utf-8", **kw)

    def image(self, url, data=None, content_type="image/png"):
        self.route(url, data if data is not None else png_bytes(), content_type=content_type)

    def get(self, url, headers=None, timeout=None, allow_redirects=True, stream=False, **kw):
        self.calls.append((url, dict(headers or {})))
        r = self.routes.get(url)
        if r is None:
            return FakeResponse(url, 404, b"not found", {"Content-Type": "text/plain"})
        if callable(r):
            return r(url, headers or {})
        status, body, h = r
        if isinstance(body, Exception):
            raise body
        return FakeResponse(url, status, body, h)

    def urls(self):
        return [c[0] for c in self.calls]


@pytest.fixture()
def web(monkeypatch):
    fw = FakeWeb()
    monkeypatch.setattr(requests, "get", fw.get)
    return fw


@pytest.fixture()
def ctx(app):
    """App context + DB session (the conftest app fixture does not push a context)."""
    from app.db import db_session
    from app.settings import update_system_settings

    import time

    from app.services import fetcher

    fetcher._content_hashes.clear()
    fetcher._favicon_attempts.clear()
    with app.app_context():
        # fixtures carry fixed dates; disable retention unless a test sets it
        update_system_settings(db_session, {"retention_days": 0})
        db_session.commit()
        yield db_session
        deadline = time.time() + 10
        while fetcher.inflight_feed_ids() and time.time() < deadline:
            time.sleep(0.02)
        db_session.rollback()
        db_session.remove()
    fetcher._content_hashes.clear()
    fetcher._favicon_attempts.clear()
