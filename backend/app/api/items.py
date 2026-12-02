"""Items: listing, state, bulk mark-read, AI actions, counts."""
from __future__ import annotations

from flask import Blueprint, jsonify, request
from sqlalchemy import and_, exists, insert, literal, select, update
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from ..db import db_session
from ..models import Item, ItemState, utcnow
from ..queries import (
    ItemFilters,
    QueryError,
    apply_item_filters,
    count_items,
    get_visible_item,
    global_counts,
    paginate_items,
    unread_counts_by_collection,
    unread_counts_by_subscription,
    visible_item_ids_query,
    visible_items_query,
)
from ..serializers import serialize_item
from . import api_error, current_user, json_body, parse_iso

bp = Blueprint("items", __name__)

TRUTHY = {"1", "true", "yes", "on"}


def _int_arg(name: str):
    raw = request.args.get(name)
    if raw in (None, ""):
        return None
    try:
        return int(raw)
    except ValueError:
        raise api_error(400, "bad_request", f"{name} must be an integer")


def _opt_int_body(body: dict, name: str):
    v = body.get(name)
    if v is None:
        return None
    if not isinstance(v, int) or isinstance(v, bool):
        raise api_error(400, "bad_request", f"{name} must be an integer")
    return v


@bp.get("/items")
def list_items():
    user = current_user()
    limit = _int_arg("limit") or 40
    limit = max(1, min(limit, 200))
    f = ItemFilters(
        subscription_id=_int_arg("subscription_id"),
        collection_id=_int_arg("collection_id"),
        tag=request.args.get("tag") or None,
        kind=request.args.get("kind") or None,
        state=request.args.get("state") or "all",
        q=(request.args.get("q") or "").strip() or None,
        since=parse_iso(request.args.get("since")),
    )
    include_content = (request.args.get("include_content") or "").lower() in TRUTHY
    cursor = request.args.get("cursor") or None
    try:
        stmt = apply_item_filters(visible_items_query(db_session, user.id), f)
        rows, next_cursor = paginate_items(
            db_session, stmt, order=request.args.get("order") or "newest", limit=limit, cursor=cursor
        )
    except QueryError as e:
        raise api_error(400, "bad_request", str(e))
    out = {
        "items": [serialize_item(i, s, st, include_content=include_content) for i, s, st in rows],
        "next_cursor": next_cursor,
    }
    if not cursor:  # total only on the first page (saves a count per scroll)
        out["total"] = count_items(db_session, user.id, f)
    return jsonify(out)


def _detail(user_id: int, item_id: int):
    row = get_visible_item(db_session, user_id, item_id)
    if row is None:
        raise api_error(404, "not_found", "Item not found")
    return row


@bp.get("/items/<int:item_id>")
def get_item(item_id: int):
    item, sub, st = _detail(current_user().id, item_id)
    return jsonify(serialize_item(item, sub, st, detail=True))


@bp.patch("/items/<int:item_id>")
def patch_item(item_id: int):
    user = current_user()
    item, sub, st = _detail(user.id, item_id)
    body = json_body()
    now = utcnow()
    if st is None:
        # INSERT OR IGNORE: two concurrent PATCHes of a never-touched item (e.g. mark-read on
        # open + a player position update) would otherwise both INSERT and one would 500.
        db_session.execute(
            sqlite_insert(ItemState)
            .values(user_id=user.id, item_id=item.id, read=False, starred=False,
                    playback_position=0.0, playback_completed=False, updated_at=now)
            .on_conflict_do_nothing(index_elements=["user_id", "item_id"])
        )
        st = db_session.get(ItemState, (user.id, item.id), populate_existing=True)
    if "read" in body:
        if not isinstance(body["read"], bool):
            raise api_error(400, "bad_request", "read must be a boolean")
        if body["read"] != bool(st.read):
            st.read_at = now if body["read"] else None
        st.read = body["read"]
    if "starred" in body:
        if not isinstance(body["starred"], bool):
            raise api_error(400, "bad_request", "starred must be a boolean")
        if body["starred"] != bool(st.starred):
            st.starred_at = now if body["starred"] else None
        st.starred = body["starred"]
    if "playback_position" in body:
        pos = body["playback_position"]
        if not isinstance(pos, (int, float)) or isinstance(pos, bool) or pos < 0:
            raise api_error(400, "bad_request", "playback_position must be a non-negative number")
        st.playback_position = float(pos)
    if "playback_completed" in body:
        if not isinstance(body["playback_completed"], bool):
            raise api_error(400, "bad_request", "playback_completed must be a boolean")
        st.playback_completed = body["playback_completed"]
    st.updated_at = now
    db_session.commit()
    return jsonify(serialize_item(item, sub, st))


MARK_READ_IDS_CAP = 5000


@bp.post("/items/mark-read")
def mark_read():
    user = current_user()
    body = json_body()
    read = body.get("read", True)
    if not isinstance(read, bool):
        raise api_error(400, "bad_request", "read must be a boolean")
    item_ids = body.get("item_ids")
    if item_ids is not None:
        if not isinstance(item_ids, list) or not all(isinstance(x, int) and not isinstance(x, bool) for x in item_ids):
            raise api_error(400, "bad_request", "item_ids must be an array of integers")
    kind = body.get("kind") or None
    f = ItemFilters(
        item_ids=item_ids,
        subscription_id=_opt_int_body(body, "subscription_id"),
        collection_id=_opt_int_body(body, "collection_id"),
        kind=kind,
        before=parse_iso(body.get("before")) if body.get("before") else None,
    )
    try:
        ids_q = visible_item_ids_query(user.id, f)
    except QueryError as e:
        raise api_error(400, "bad_request", str(e))
    # Never let the subquery auto-correlate with the UPDATE/INSERT target tables.
    ids_sub = ids_q.correlate(None)
    now = utcnow()
    updated = 0
    # The exact ids this call changes, so clients can offer a precise Undo (capped to keep responses small).
    already_read = exists().where(
        and_(ItemState.item_id == Item.id, ItemState.user_id == user.id, ItemState.read.is_(True))
    )
    changing = select(Item.id).where(Item.id.in_(ids_sub)).where(~already_read if read else already_read)
    changed_ids = [row[0] for row in db_session.execute(changing.limit(MARK_READ_IDS_CAP + 1))]
    if read:
        res = db_session.execute(
            update(ItemState)
            .where(ItemState.user_id == user.id, ItemState.read.is_(False), ItemState.item_id.in_(ids_sub))
            .values(read=True, read_at=now, updated_at=now)
            .execution_options(synchronize_session=False)
        )
        updated += res.rowcount or 0
        missing = (
            select(
                literal(user.id), Item.id, literal(True), literal(now), literal(False),
                literal(0.0), literal(False), literal(now),
            )
            .where(Item.id.in_(ids_sub))
            .where(~exists().where(and_(ItemState.item_id == Item.id, ItemState.user_id == user.id)))
        )
        res = db_session.execute(
            insert(ItemState).from_select(
                ["user_id", "item_id", "read", "read_at", "starred", "playback_position",
                 "playback_completed", "updated_at"],
                missing,
            )
        )
        updated += res.rowcount or 0
    else:
        res = db_session.execute(
            update(ItemState)
            .where(ItemState.user_id == user.id, ItemState.read.is_(True), ItemState.item_id.in_(ids_sub))
            .values(read=False, read_at=None, updated_at=now)
            .execution_options(synchronize_session=False)
        )
        updated += res.rowcount or 0
    db_session.commit()
    body_out: dict = {"updated": updated}
    if len(changed_ids) <= MARK_READ_IDS_CAP:
        body_out["item_ids"] = changed_ids
    return jsonify(body_out)


def _ai_action(item_id: int, fn_name: str):
    user = current_user()
    item, sub, st = _detail(user.id, item_id)
    from ..services import ai

    try:
        getattr(ai, fn_name)(db_session, item)
    except ai.AIDisabled as e:
        raise api_error(409, "ai_disabled", str(e) or "AI features are disabled")
    except ai.AIError as e:
        db_session.commit()  # persist error status fields the service may have written
        raise api_error(502, "ai_error", str(e) or "AI request failed")
    db_session.commit()
    db_session.expire(item, ["tags"])
    item, sub, st = _detail(user.id, item_id)
    return jsonify(serialize_item(item, sub, st, detail=True))


@bp.post("/items/<int:item_id>/summarize")
def summarize_item(item_id: int):
    return _ai_action(item_id, "summarize_item")


@bp.post("/items/<int:item_id>/tag")
def tag_item(item_id: int):
    return _ai_action(item_id, "tag_item")


@bp.get("/counts")
def counts():
    user = current_user()
    out = global_counts(db_session, user.id)
    out["subscriptions"] = {str(k): v for k, v in unread_counts_by_subscription(db_session, user.id).items()}
    out["collections"] = {str(k): v for k, v in unread_counts_by_collection(db_session, user.id).items()}
    return jsonify(out)
