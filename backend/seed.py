"""Seed BloomScroll with a handful of real feeds in sensible collections.

    cd backend && .venv/bin/python seed.py              # default user, fetch each feed now
    .venv/bin/python seed.py --user Alice               # another user (created if missing)
    .venv/bin/python seed.py --no-fetch                 # create rows only; the scheduler fetches later

Uses the fetcher service (app.services.fetcher.ensure_feed) exactly like POST /subscriptions,
skips feeds that fail and prints a summary. Safe to re-run (existing subscriptions are kept;
missing collection memberships are added).
"""
from __future__ import annotations

import argparse
import os
import sys
import time

os.environ.setdefault("BLOOMSCROLL_SCHEDULER", "0")  # don't start background jobs from a CLI

from sqlalchemy import func, select  # noqa: E402

from app import create_app  # noqa: E402
from app.db import db_session  # noqa: E402
from app.models import Collection, Subscription, User  # noqa: E402

COLLECTIONS = {
    "Tech": ("#5b7cfa", "cpu"),
    "News": ("#e8590c", "newspaper"),
    "Science": ("#2f9e44", "telescope"),
    "Fun": ("#f59f00", "smile"),
    "Podcasts": ("#ae3ec9", "podcast"),
}

# (url, [collections]) — a few appear in two collections to exercise many-to-many.
FEEDS: list[tuple[str, list[str]]] = [
    ("https://www.theverge.com/rss/index.xml", ["Tech", "News"]),        # Atom 1.0
    ("https://xkcd.com/atom.xml", ["Fun"]),                             # Atom 1.0, image-only entries
    ("https://feeds.arstechnica.com/arstechnica/index", ["Tech"]),       # RSS 2.0 with media:*
    ("https://hnrss.org/frontpage", ["Tech", "News"]),                   # RSS 2.0, link posts
    ("https://www.nasa.gov/feeds/iotd-feed/", ["Science"]),              # image of the day
    ("https://www.smithsonianmag.com/rss/latest_articles/", ["Science"]),
    ("https://github.blog/feed/", ["Tech"]),
    # Podcasts with good artwork
    ("https://feeds.npr.org/510289/podcast.xml", ["Podcasts"]),          # Planet Money
    ("https://feeds.simplecast.com/54nAGcIl", ["Podcasts", "News"]),     # The Daily
    ("https://feeds.megaphone.fm/darknetdiaries", ["Podcasts", "Tech"]),  # Darknet Diaries
    ("https://feeds.simplecast.com/BqbsxVfO", ["Podcasts", "Fun"]),      # 99% Invisible
]


def _user(arg: str | None) -> User:
    if not arg:
        return db_session.execute(select(User).order_by(User.id)).scalars().first()
    if arg.isdigit():
        u = db_session.get(User, int(arg))
        if u is None:
            sys.exit(f"No user with id {arg}")
        return u
    u = db_session.execute(select(User).where(User.name == arg)).scalar_one_or_none()
    if u is None:
        u = User(name=arg, settings={})
        db_session.add(u)
        db_session.commit()
        print(f"Created user {arg!r} (id {u.id})")
    return u


def _collection(user: User, name: str) -> Collection:
    c = db_session.execute(
        select(Collection).where(Collection.user_id == user.id, Collection.name == name)
    ).scalar_one_or_none()
    if c is None:
        color, icon = COLLECTIONS.get(name, (None, None))
        pos = db_session.execute(select(func.max(Collection.position)).where(Collection.user_id == user.id)).scalar()
        c = Collection(user_id=user.id, name=name, color=color, icon=icon, position=(pos + 1) if pos is not None else 0)
        db_session.add(c)
        db_session.flush()
    return c


def seed(user_arg: str | None = None, fetch: bool = True) -> int:
    from app.services.fetcher import ensure_feed

    user = _user(user_arg)
    print(f"Seeding {len(FEEDS)} feeds for user {user.name!r} (id {user.id}){'' if fetch else ' without fetching'}…\n")
    ok, skipped, failed = [], [], []
    for url, collections in FEEDS:
        t0 = time.monotonic()
        try:
            feed = ensure_feed(db_session, url, fetch=fetch)
            sub = db_session.execute(
                select(Subscription).where(Subscription.user_id == user.id, Subscription.feed_id == feed.id)
            ).scalar_one_or_none()
            existed = sub is not None
            if sub is None:
                pos = db_session.execute(
                    select(func.max(Subscription.position)).where(Subscription.user_id == user.id)
                ).scalar()
                sub = Subscription(user_id=user.id, feed_id=feed.id, prefs={},
                                   position=(pos + 1) if pos is not None else 0)
                db_session.add(sub)
                db_session.flush()
            for name in collections:
                c = _collection(user, name)
                if sub not in c.subscriptions:
                    c.subscriptions.append(sub)
            db_session.commit()
            n_items = len(feed.items)
            label = f"{feed.title or url} [{feed.kind}/{feed.format or '?'}] {n_items} items"
            (skipped if existed else ok).append(label)
            print(f"  {'=' if existed else '+'} {label} -> {', '.join(collections)} ({time.monotonic() - t0:.1f}s)")
        except Exception as e:  # noqa: BLE001 - keep going on any failure
            db_session.rollback()
            failed.append((url, str(e)))
            print(f"  ! {url}: {e}")

    print(f"\nDone: {len(ok)} added, {len(skipped)} already subscribed, {len(failed)} failed.")
    for url, err in failed:
        print(f"  failed: {url} — {err}")
    return 1 if failed and not (ok or skipped) else 0


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--user", help="user id or name (created if a new name); default: first user")
    p.add_argument("--no-fetch", action="store_true", help="don't fetch now; feeds are fetched by the scheduler")
    args = p.parse_args()
    app = create_app()
    with app.app_context():
        try:
            code = seed(args.user, fetch=not args.no_fetch)
        finally:
            db_session.remove()
    sys.exit(code)


if __name__ == "__main__":
    main()
