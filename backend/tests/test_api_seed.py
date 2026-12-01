"""seed.py runs against a fake fetcher (never the network in tests)."""
import sys
from pathlib import Path

from test_api_helpers import ensure_exc, fake_service

from app.models import Feed

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import seed  # noqa: E402


def test_seed_with_fake_fetcher(app, client, monkeypatch):
    mod = fake_service(monkeypatch, "fetcher")
    fetch_error = ensure_exc(mod, "FetchError")

    def ensure_feed(session, url, *, fetch=True, title=None):
        if "xkcd" in url:
            raise fetch_error("boom")
        f = session.query(Feed).filter_by(url=url).one_or_none()
        if f is None:
            f = Feed(url=url, title=url, kind="podcast" if "podcast" in url else "article")
            session.add(f)
            session.flush()
        return f

    monkeypatch.setattr(mod, "ensure_feed", ensure_feed, raising=False)
    with app.app_context():
        assert seed.seed(None, fetch=False) == 0
        assert seed.seed(None, fetch=False) == 0  # idempotent
    subs = client.get("/api/v1/subscriptions").get_json()
    assert len(subs) == len(seed.FEEDS) - 1
    cols = {c["name"]: c for c in client.get("/api/v1/collections").get_json()}
    assert set(cols) == set(seed.COLLECTIONS)
    multi = [s for s in subs if len(s["collection_ids"]) > 1]
    assert multi
