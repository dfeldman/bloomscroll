"""Item expiry.

Policy (docs/ARCHITECTURE.md): delete items older than the retention period
(feed.retention_days ?? system retention_days; 0 = never) EXCEPT
  * items starred by anyone,
  * items with podcast playback in progress (position > 0 and not completed) for anyone,
  * the newest `min_items_per_feed` items of each feed,
  * unread items when `expire_unread` is False ("unread" = some subscriber of the feed has
    no ItemState with read=True for the item).
Deleted items get ExpiredGuid tombstones so they are not re-imported. Cached item images
no longer referenced by any item/feed are removed. The session is flushed, not committed.
"""
from __future__ import annotations

import logging
from collections import defaultdict
from datetime import timedelta

from sqlalchemy import and_, delete, exists, func, literal, not_, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from ..models import ExpiredGuid, Feed, Item, ItemState, ItemTag, Subscription, utcnow
from ..settings import get_system_settings
from . import images as images_svc

log = logging.getLogger(__name__)

CHUNK = 500


def _expirable_ids(session: Session, feed_ids: list[int], cutoff, min_items: int, expire_unread: bool):
    ranked = (
        select(
            Item.id.label("id"),
            Item.feed_id.label("feed_id"),
            Item.guid.label("guid"),
            Item.image_path.label("image_path"),
            Item.published_at.label("published_at"),
            func.row_number()
            .over(partition_by=Item.feed_id, order_by=(Item.published_at.desc(), Item.id.desc()))
            .label("rn"),
        )
        .where(Item.feed_id.in_(feed_ids))
        .subquery()
    )
    starred = exists().where(and_(ItemState.item_id == ranked.c.id, ItemState.starred.is_(True)))
    in_progress = exists().where(
        and_(
            ItemState.item_id == ranked.c.id,
            ItemState.playback_position > 0,
            ItemState.playback_completed.is_(False),
        )
    )
    q = select(ranked.c.id, ranked.c.feed_id, ranked.c.guid, ranked.c.image_path).where(
        ranked.c.published_at < cutoff,
        ranked.c.rn > min_items,
        not_(starred),
        not_(in_progress),
    )
    if not expire_unread:
        # explicit correlation: the inner EXISTS refers to the outer `ranked` two levels up
        read_by_sub = (
            select(literal(1))
            .where(
                ItemState.item_id == ranked.c.id,
                ItemState.user_id == Subscription.user_id,
                ItemState.read.is_(True),
            )
            .correlate_except(ItemState)
            .exists()
        )
        unread_by_someone = (
            select(literal(1))
            .where(Subscription.feed_id == ranked.c.feed_id, not_(read_by_sub))
            .correlate_except(Subscription)
            .exists()
        )
        q = q.where(not_(unread_by_someone))
    return session.execute(q).all()


def expire_items(session: Session) -> int:
    settings = get_system_settings(session)
    try:
        default_days = int(settings.get("retention_days") or 0)
    except (TypeError, ValueError):
        default_days = 0
    try:
        min_items = max(0, int(settings.get("min_items_per_feed") or 0))
    except (TypeError, ValueError):
        min_items = 0
    expire_unread = bool(settings.get("expire_unread", True))

    groups: dict[int, list[int]] = defaultdict(list)
    for fid, days in session.execute(select(Feed.id, Feed.retention_days)):
        eff = default_days if days is None else days
        try:
            eff = int(eff or 0)
        except (TypeError, ValueError):
            eff = 0
        if eff > 0:
            groups[eff].append(fid)
    if not groups:
        return 0

    now = utcnow()
    rows = []
    for days, fids in groups.items():
        cutoff = now - timedelta(days=days)
        for i in range(0, len(fids), CHUNK):
            rows.extend(_expirable_ids(session, fids[i:i + CHUNK], cutoff, min_items, expire_unread))
    if not rows:
        return 0

    ids = [r.id for r in rows]
    image_paths = {r.image_path for r in rows if r.image_path}

    # tombstones
    tomb = [{"feed_id": r.feed_id, "guid": r.guid, "expired_at": now} for r in rows]
    for i in range(0, len(tomb), CHUNK):
        session.execute(
            sqlite_insert(ExpiredGuid).values(tomb[i:i + CHUNK]).on_conflict_do_nothing(
                index_elements=["feed_id", "guid"]
            )
        )
    # bulk delete (ItemState / ItemTag go via ON DELETE CASCADE; foreign_keys pragma is on)
    for i in range(0, len(ids), CHUNK):
        chunk = ids[i:i + CHUNK]
        session.execute(delete(ItemTag).where(ItemTag.item_id.in_(chunk)).execution_options(synchronize_session=False))
        session.execute(delete(ItemState).where(ItemState.item_id.in_(chunk)).execution_options(synchronize_session=False))
        session.execute(delete(Item).where(Item.id.in_(chunk)).execution_options(synchronize_session=False))
    session.flush()

    # cached images not shared with remaining items / feeds
    if image_paths:
        paths = list(image_paths)
        still_used: set[str] = set()
        for i in range(0, len(paths), CHUNK):
            chunk = paths[i:i + CHUNK]
            still_used.update(session.execute(select(Item.image_path).where(Item.image_path.in_(chunk))).scalars())
            still_used.update(session.execute(select(Feed.image_path).where(Feed.image_path.in_(chunk))).scalars())
        for p in image_paths - still_used:
            images_svc.delete_media(p)

    # expire stale ORM objects for deleted rows that may be in the identity map
    deleted = set(ids)
    for obj in list(session.identity_map.values()):
        if isinstance(obj, Item) and obj.id in deleted:
            session.expunge(obj)
    log.info("expired %d items", len(ids))
    return len(ids)
