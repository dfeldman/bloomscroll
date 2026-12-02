"""Reusable query helpers for the HTTP API (owned by BE-API).

Visibility rule: a user only ever sees items of feeds they subscribe to. Every item query
joins Item -> the user's Subscription (by feed_id) and LEFT OUTER joins the user's ItemState.
Unread == no ItemState row OR ItemState.read is False.
"""
from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, contains_eager, selectinload

from .db import fold_text
from .models import (
    Feed,
    Item,
    ItemState,
    ItemTag,
    Subscription,
    Tag,
    subscription_collections,
)

ITEM_KINDS = ("article", "podcast")
ITEM_STATES = ("all", "unread", "read", "starred", "in_progress")


class QueryError(ValueError):
    """Invalid filter value (mapped to 400 by the API layer)."""


def like_pattern(term: str) -> str:
    """`%term%` for a case-insensitive substring LIKE, with LIKE wildcards escaped (use escape="\\")."""
    t = fold_text(term.strip()).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{t}%"


# ---------------------------------------------------------------- joins / predicates

def _sub_join(user_id: int):
    return and_(Subscription.feed_id == Item.feed_id, Subscription.user_id == user_id)


def _state_join(user_id: int):
    return and_(ItemState.item_id == Item.id, ItemState.user_id == user_id)


def unread_predicate():
    """Use only on a query that outer-joins ItemState."""
    return or_(ItemState.item_id.is_(None), ItemState.read.is_(False))


def in_progress_predicate():
    return and_(
        ItemState.playback_position > 0,
        ItemState.playback_completed.is_(False),
    )


def collection_subscription_ids(collection_id: int):
    return select(subscription_collections.c.subscription_id).where(
        subscription_collections.c.collection_id == collection_id
    )


def tag_item_ids(tag_name: str):
    return (
        select(ItemTag.item_id)
        .join(Tag, Tag.id == ItemTag.tag_id)
        .where(Tag.name == tag_name.strip().lower())
    )


# ---------------------------------------------------------------- visible items

def _uid(user) -> int:
    return user.id if hasattr(user, "id") else int(user)


def visible_items_query(session: Session | None, user_id) -> Select:
    """`select(Item, Subscription, ItemState)` for the user's visible items (user or user id).

    Item.feed is eagerly populated (contains_eager) and Item.tags selectin-loaded, so
    serializing a page costs a constant number of queries.
    """
    user_id = _uid(user_id)
    return (
        select(Item, Subscription, ItemState)
        .join(Subscription, _sub_join(user_id))
        .join(Feed, Feed.id == Item.feed_id)
        .outerjoin(ItemState, _state_join(user_id))
        .options(
            contains_eager(Item.feed),
            selectinload(Item.tags).selectinload(ItemTag.tag),
        )
    )


@dataclass
class ItemFilters:
    subscription_id: Optional[int] = None
    collection_id: Optional[int] = None
    tag: Optional[str] = None
    kind: Optional[str] = None
    state: str = "all"
    q: Optional[str] = None
    since: Optional[datetime] = None
    before: Optional[datetime] = None
    item_ids: Optional[list[int]] = None


def apply_item_filters(stmt: Select, f: ItemFilters, *, has_state_join: bool = True) -> Select:
    """Apply filters to a statement that already joins Subscription, Feed and (outer) ItemState."""
    if f.item_ids is not None:
        stmt = stmt.where(Item.id.in_(f.item_ids))
    if f.subscription_id is not None:
        stmt = stmt.where(Subscription.id == f.subscription_id)
    if f.collection_id is not None:
        stmt = stmt.where(Subscription.id.in_(collection_subscription_ids(f.collection_id)))
    if f.tag:
        stmt = stmt.where(Item.id.in_(tag_item_ids(f.tag)))
    if f.kind:
        if f.kind not in ITEM_KINDS:
            raise QueryError(f"Invalid kind: {f.kind}")
        stmt = stmt.where(Feed.kind == f.kind)
    state = f.state or "all"
    if state not in ITEM_STATES:
        raise QueryError(f"Invalid state: {state}")
    if state != "all":
        assert has_state_join
        if state == "unread":
            stmt = stmt.where(unread_predicate())
        elif state == "read":
            stmt = stmt.where(ItemState.read.is_(True))
        elif state == "starred":
            stmt = stmt.where(ItemState.starred.is_(True))
        elif state == "in_progress":
            stmt = stmt.where(in_progress_predicate())
    if f.q:
        like = like_pattern(f.q)
        stmt = stmt.where(
            or_(
                func.bs_fold(func.coalesce(Item.title, "")).like(like, escape="\\"),
                func.bs_fold(func.coalesce(Item.excerpt, "")).like(like, escape="\\"),
                func.bs_fold(func.coalesce(Item.author, "")).like(like, escape="\\"),
                # Full article text last: OR short-circuits, so the costlier HTML scan only runs
                # for rows whose title/excerpt/author didn't match.
                func.bs_fold_html(Item.content_html).like(like, escape="\\"),
            )
        )
    if f.since is not None:
        stmt = stmt.where(Item.published_at >= f.since)
    if f.before is not None:
        stmt = stmt.where(Item.published_at <= f.before)
    return stmt


def visible_item_ids_query(user_id, f: ItemFilters | None = None) -> Select:
    """`select(Item.id)` of visible items matching filters (for bulk updates / counts)."""
    user_id = _uid(user_id)
    f = f or ItemFilters()
    stmt = (
        select(Item.id)
        .join(Subscription, _sub_join(user_id))
        .join(Feed, Feed.id == Item.feed_id)
        .outerjoin(ItemState, _state_join(user_id))
    )
    return apply_item_filters(stmt, f)


def get_visible_item(session: Session, user_id: int, item_id: int):
    """(Item, Subscription, ItemState|None) or None."""
    row = session.execute(visible_items_query(session, user_id).where(Item.id == item_id)).first()
    return tuple(row) if row else None


# ---------------------------------------------------------------- cursor pagination

def encode_cursor(published_at: datetime, item_id: int) -> str:
    raw = json.dumps([published_at.isoformat(), item_id], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, int]:
    try:
        pad = "=" * (-len(cursor) % 4)
        ts, item_id = json.loads(base64.urlsafe_b64decode(cursor + pad))
        return datetime.fromisoformat(ts), int(item_id)
    except Exception as e:  # noqa: BLE001
        raise QueryError("Invalid cursor") from e


def paginate_items(
    session: Session,
    stmt: Select,
    *,
    order: str = "newest",
    limit: int = 40,
    cursor: str | None = None,
) -> tuple[list[tuple[Item, Subscription, Optional[ItemState]]], Optional[str]]:
    """Keyset pagination over (published_at, id). Returns (rows, next_cursor)."""
    if order not in ("newest", "oldest"):
        raise QueryError(f"Invalid order: {order}")
    if cursor:
        ts, cid = decode_cursor(cursor)
        if order == "newest":
            stmt = stmt.where(or_(Item.published_at < ts, and_(Item.published_at == ts, Item.id < cid)))
        else:
            stmt = stmt.where(or_(Item.published_at > ts, and_(Item.published_at == ts, Item.id > cid)))
    if order == "newest":
        stmt = stmt.order_by(Item.published_at.desc(), Item.id.desc())
    else:
        stmt = stmt.order_by(Item.published_at.asc(), Item.id.asc())
    rows = [tuple(r) for r in session.execute(stmt.limit(limit + 1)).all()]
    next_cursor = None
    if len(rows) > limit:
        rows = rows[:limit]
        last = rows[-1][0]
        next_cursor = encode_cursor(last.published_at, last.id)
    return rows, next_cursor


def count_items(session: Session, user_id: int, f: ItemFilters) -> int:
    sub = visible_item_ids_query(user_id, f).subquery()
    return session.execute(select(func.count()).select_from(sub)).scalar_one()


# ---------------------------------------------------------------- aggregate counts

def unread_counts_by_subscription(session: Session, user_id: int) -> dict[int, int]:
    """{subscription_id: unread} for every subscription of the user (zeros included). One query."""
    stmt = (
        select(Subscription.id, func.count(Item.id))
        .select_from(Subscription)
        .outerjoin(Item, Item.feed_id == Subscription.feed_id)
        .outerjoin(ItemState, _state_join(user_id))
        .where(Subscription.user_id == user_id)
        .where(or_(Item.id.is_(None), unread_predicate()))
        .group_by(Subscription.id)
    )
    out = {sid: 0 for sid in session.execute(select(Subscription.id).where(Subscription.user_id == user_id)).scalars()}
    for sid, n in session.execute(stmt):
        out[sid] = n
    return out


def total_counts_by_subscription(session: Session, user_id: int) -> dict[int, int]:
    stmt = (
        select(Subscription.id, func.count(Item.id))
        .select_from(Subscription)
        .outerjoin(Item, Item.feed_id == Subscription.feed_id)
        .where(Subscription.user_id == user_id)
        .group_by(Subscription.id)
    )
    return {sid: n for sid, n in session.execute(stmt)}


def unread_counts_by_collection(session: Session, user_id: int, collection_ids: Iterable[int] | None = None) -> dict[int, int]:
    """{collection_id: unread} for the user's collections (zeros included). One aggregate query.
    A user has at most one subscription per feed, so a plain count never double-counts items."""
    from .models import Collection

    stmt = (
        select(subscription_collections.c.collection_id, func.count(Item.id))
        .select_from(subscription_collections)
        .join(Subscription, Subscription.id == subscription_collections.c.subscription_id)
        .join(Item, Item.feed_id == Subscription.feed_id)
        .outerjoin(ItemState, _state_join(user_id))
        .where(Subscription.user_id == user_id)
        .where(unread_predicate())
        .group_by(subscription_collections.c.collection_id)
    )
    ids_stmt = select(Collection.id).where(Collection.user_id == user_id)
    if collection_ids is not None:
        ids = list(collection_ids)
        stmt = stmt.where(subscription_collections.c.collection_id.in_(ids))
        ids_stmt = ids_stmt.where(Collection.id.in_(ids))
    out = {cid: 0 for cid in session.execute(ids_stmt).scalars()}
    for cid, n in session.execute(stmt):
        if cid in out:
            out[cid] = n
    return out


def global_counts(session: Session, user_id: int) -> dict[str, Any]:
    """Totals for the Counts payload in one aggregate query."""
    unread = unread_predicate()
    stmt = (
        select(
            func.count(Item.id).filter(unread),
            func.count(Item.id).filter(ItemState.starred.is_(True)),
            func.count(Item.id).filter(in_progress_predicate()),
            func.count(Item.id).filter(and_(unread, Feed.kind == "podcast")),
        )
        .select_from(Item)
        .join(Subscription, _sub_join(user_id))
        .join(Feed, Feed.id == Item.feed_id)
        .outerjoin(ItemState, _state_join(user_id))
    )
    u, s, p, pu = session.execute(stmt).one()
    return {"unread": u or 0, "starred": s or 0, "in_progress": p or 0, "podcasts_unread": pu or 0}


def tag_counts(session: Session, user_id: int, *, limit: int = 100, q: str | None = None) -> list[tuple[str, int]]:
    cnt = func.count(func.distinct(ItemTag.item_id))
    stmt = (
        select(Tag.name, cnt)
        .join(ItemTag, ItemTag.tag_id == Tag.id)
        .join(Item, Item.id == ItemTag.item_id)
        .join(Subscription, _sub_join(user_id))
        .group_by(Tag.id, Tag.name)
        .order_by(cnt.desc(), Tag.name.asc())
        .limit(limit)
    )
    if q:
        stmt = stmt.where(func.bs_fold(Tag.name).like(like_pattern(q), escape="\\"))
    return [(name, n) for name, n in session.execute(stmt)]
