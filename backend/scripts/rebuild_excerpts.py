"""Recompute Item.excerpt from the stored (sanitized) content_html for existing items.

Use after improving make_excerpt (e.g. photo-credit/caption stripping):
    cd backend && .venv/bin/python scripts/rebuild_excerpts.py [--dry-run]
Honours BLOOMSCROLL_DATA_DIR / BLOOMSCROLL_DATABASE_URL like the server. Safe to run while the
server is up (small batches, short write transactions).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("BLOOMSCROLL_SCHEDULER", "0")

BATCH = 200


def rebuild(dry_run: bool = False) -> tuple[int, int]:
    """Returns (items scanned, excerpts changed)."""
    from sqlalchemy import select

    from app.db import session_scope
    from app.models import Item
    from app.services.fetcher import _image_caption
    from app.services.sanitize import make_excerpt

    scanned = changed = 0
    last_id = 0
    while True:
        with session_scope() as s:
            rows = s.execute(
                select(Item).where(Item.id > last_id, Item.content_html.is_not(None)).order_by(Item.id).limit(BATCH)
            ).scalars().all()
            if not rows:
                break
            for it in rows:
                scanned += 1
                new = make_excerpt(it.content_html) or _image_caption(it.content_html) or None
                if new and new != it.excerpt:
                    changed += 1
                    if not dry_run:
                        it.excerpt = new
            last_id = rows[-1].id
            if dry_run:
                s.rollback()
    return scanned, changed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="report how many would change, write nothing")
    args = ap.parse_args(argv)
    from app import create_app

    create_app()  # initialises the engine (scheduler disabled above)
    scanned, changed = rebuild(dry_run=args.dry_run)
    verb = "would change" if args.dry_run else "updated"
    print(f"scanned {scanned} items, {verb} {changed} excerpts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
