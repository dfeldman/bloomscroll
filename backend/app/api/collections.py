"""Collections (many-to-many with subscriptions)."""
from __future__ import annotations

import re

from flask import Blueprint, jsonify
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from ..db import db_session
from ..models import Collection, Subscription
from ..queries import unread_counts_by_collection
from ..serializers import serialize_collection
from . import api_error, current_user, json_body

bp = Blueprint("collections", __name__)

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _id_list(raw, field: str) -> list[int]:
    if not isinstance(raw, list) or not all(isinstance(x, int) and not isinstance(x, bool) for x in raw):
        raise api_error(400, "bad_request", f"{field} must be an array of integers")
    return list(dict.fromkeys(raw))


def user_subscriptions(user_id: int, ids: list[int]) -> list[Subscription]:
    """Load the user's subscriptions with these ids; 400 if any id isn't theirs."""
    if not ids:
        return []
    subs = db_session.execute(
        select(Subscription).where(Subscription.user_id == user_id, Subscription.id.in_(ids))
    ).scalars().all()
    found = {s.id for s in subs}
    missing = [i for i in ids if i not in found]
    if missing:
        raise api_error(400, "bad_request", "Unknown subscription id(s)", {"subscription_ids": missing})
    return list(subs)


def _get_collection(user_id: int, collection_id: int) -> Collection:
    c = db_session.execute(
        select(Collection)
        .where(Collection.id == collection_id, Collection.user_id == user_id)
        .options(selectinload(Collection.subscriptions))
    ).scalar_one_or_none()
    if c is None:
        raise api_error(404, "not_found", "Collection not found")
    return c


def _commit_or_conflict(name: str | None) -> None:
    """Commit; a concurrent request that created the same (user, name) first -> 409, not 500."""
    try:
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
        raise api_error(409, "conflict", f"A collection named '{name}' already exists")


def _one(user_id: int, c: Collection):
    return jsonify(serialize_collection(c, unread_counts_by_collection(db_session, user_id, [c.id])))


def _all(user_id: int):
    cols = db_session.execute(
        select(Collection)
        .where(Collection.user_id == user_id)
        .order_by(Collection.position, Collection.id)
        .options(selectinload(Collection.subscriptions))
    ).scalars().all()
    counts = unread_counts_by_collection(db_session, user_id)
    return jsonify([serialize_collection(c, counts) for c in cols])


def _apply_fields(c: Collection, body: dict, user_id: int) -> None:
    if "name" in body:
        name = body["name"]
        if not isinstance(name, str) or not name.strip():
            raise api_error(400, "bad_request", "name is required")
        name = name.strip()[:120]
        dup = db_session.execute(
            select(Collection.id).where(
                Collection.user_id == user_id,
                func.lower(Collection.name) == name.lower(),
                Collection.id != (c.id or -1),
            )
        ).first()
        if dup:
            raise api_error(409, "conflict", f"A collection named '{name}' already exists")
        c.name = name
    if "color" in body:
        color = body["color"]
        if color is not None and (not isinstance(color, str) or not HEX_RE.match(color)):
            raise api_error(400, "bad_request", "color must be #rrggbb or null")
        c.color = color.lower() if color else None
    if "icon" in body:
        icon = body["icon"]
        if icon is not None and not isinstance(icon, str):
            raise api_error(400, "bad_request", "icon must be a string or null")
        c.icon = (icon or None) and icon[:48]
    if "description" in body:
        d = body["description"]
        if d is not None and not isinstance(d, str):
            raise api_error(400, "bad_request", "description must be a string or null")
        c.description = d or None
    if "position" in body:
        pos = body["position"]
        if not isinstance(pos, int) or isinstance(pos, bool):
            raise api_error(400, "bad_request", "position must be an integer")
        c.position = pos
    if "subscription_ids" in body:
        ids = _id_list(body["subscription_ids"] or [], "subscription_ids")
        c.subscriptions = user_subscriptions(user_id, ids)


@bp.get("/collections")
def list_collections():
    return _all(current_user().id)


@bp.post("/collections")
def create_collection():
    user = current_user()
    body = json_body()
    if "name" not in body:
        raise api_error(400, "bad_request", "name is required")
    max_pos = db_session.execute(
        select(func.max(Collection.position)).where(Collection.user_id == user.id)
    ).scalar()
    c = Collection(user_id=user.id, position=(max_pos + 1) if max_pos is not None else 0)
    c.subscriptions = []
    body = {k: v for k, v in body.items() if k != "position"}
    _apply_fields(c, body, user.id)
    db_session.add(c)
    _commit_or_conflict(c.name)
    return _one(user.id, c), 201


@bp.patch("/collections/<int:collection_id>")
def update_collection(collection_id: int):
    user = current_user()
    c = _get_collection(user.id, collection_id)
    _apply_fields(c, json_body(), user.id)
    _commit_or_conflict(c.name)
    return _one(user.id, c)


@bp.delete("/collections/<int:collection_id>")
def delete_collection(collection_id: int):
    user = current_user()
    c = _get_collection(user.id, collection_id)
    db_session.delete(c)
    db_session.commit()
    return "", 204


@bp.post("/collections/reorder")
def reorder_collections():
    user = current_user()
    ids = _id_list(json_body().get("ids"), "ids")
    cols = db_session.execute(
        select(Collection).where(Collection.user_id == user.id).order_by(Collection.position, Collection.id)
    ).scalars().all()
    by_id = {c.id: c for c in cols}
    missing = [i for i in ids if i not in by_id]
    if missing:
        raise api_error(400, "bad_request", "Unknown collection id(s)", {"ids": missing})
    ordered = [by_id[i] for i in ids] + [c for c in cols if c.id not in set(ids)]
    for pos, c in enumerate(ordered):
        c.position = pos
    db_session.commit()
    return _all(user.id)


@bp.post("/collections/<int:collection_id>/subscriptions")
def add_subscriptions(collection_id: int):
    user = current_user()
    c = _get_collection(user.id, collection_id)
    ids = _id_list(json_body().get("subscription_ids"), "subscription_ids")
    existing = {s.id for s in c.subscriptions}
    for s in user_subscriptions(user.id, ids):
        if s.id not in existing:
            c.subscriptions.append(s)
    db_session.commit()
    return _one(user.id, c)


@bp.delete("/collections/<int:collection_id>/subscriptions/<int:sub_id>")
def remove_subscription(collection_id: int, sub_id: int):
    user = current_user()
    c = _get_collection(user.id, collection_id)
    c.subscriptions = [s for s in c.subscriptions if s.id != sub_id]
    db_session.commit()
    return _one(user.id, c)
