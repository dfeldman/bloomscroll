"""Users & per-user settings."""
from __future__ import annotations

import re

from flask import Blueprint, jsonify
from sqlalchemy import delete, func, select

from ..db import db_session
from ..models import Feed, Subscription, User
from ..serializers import effective_user_settings, merge_settings, serialize_user
from . import api_error, current_user, json_body

bp = Blueprint("users", __name__)

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _get_user(user_id: int) -> User:
    u = db_session.get(User, user_id)
    if u is None:
        raise api_error(404, "not_found", "User not found")
    return u


def _clean_name(raw) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise api_error(400, "bad_request", "name is required")
    name = raw.strip()
    if len(name) > 80:
        raise api_error(400, "bad_request", "name is too long (max 80)")
    return name


def _clean_color(raw) -> str:
    if not isinstance(raw, str) or not HEX_RE.match(raw):
        raise api_error(400, "bad_request", "avatar_color must be #rrggbb")
    return raw.lower()


def _ensure_unique_name(name: str, exclude_id: int | None = None) -> None:
    stmt = select(User.id).where(func.lower(User.name) == name.lower())
    if exclude_id is not None:
        stmt = stmt.where(User.id != exclude_id)
    if db_session.execute(stmt).first():
        raise api_error(409, "conflict", f"A user named '{name}' already exists")


@bp.get("/users")
def list_users():
    users = db_session.execute(select(User).order_by(User.id)).scalars().all()
    return jsonify([serialize_user(u) for u in users])


@bp.post("/users")
def create_user():
    body = json_body()
    name = _clean_name(body.get("name"))
    _ensure_unique_name(name)
    user = User(name=name, settings={})
    if body.get("avatar_color") is not None:
        user.avatar_color = _clean_color(body["avatar_color"])
    db_session.add(user)
    db_session.commit()
    return jsonify(serialize_user(user)), 201


@bp.patch("/users/<int:user_id>")
def update_user(user_id: int):
    user = _get_user(user_id)
    body = json_body()
    if "name" in body:
        name = _clean_name(body["name"])
        _ensure_unique_name(name, exclude_id=user.id)
        user.name = name
    if "avatar_color" in body and body["avatar_color"] is not None:
        user.avatar_color = _clean_color(body["avatar_color"])
    db_session.commit()
    return jsonify(serialize_user(user))


@bp.delete("/users/<int:user_id>")
def delete_user(user_id: int):
    user = _get_user(user_id)
    if db_session.query(User).count() <= 1:
        raise api_error(400, "bad_request", "Cannot delete the last user")
    feed_ids = set(
        db_session.execute(select(Subscription.feed_id).where(Subscription.user_id == user.id)).scalars()
    )
    db_session.delete(user)
    db_session.flush()
    # Drop feeds nobody subscribes to any more.
    if feed_ids:
        still = set(
            db_session.execute(
                select(Subscription.feed_id).where(Subscription.feed_id.in_(feed_ids))
            ).scalars()
        )
        orphans = feed_ids - still
        if orphans:
            db_session.execute(delete(Feed).where(Feed.id.in_(orphans)))
    db_session.commit()
    return "", 204


@bp.get("/me")
def me():
    return jsonify(serialize_user(current_user()))


@bp.get("/me/settings")
def get_my_settings():
    return jsonify(effective_user_settings(current_user()))


@bp.patch("/me/settings")
def patch_my_settings():
    user = current_user()
    body = json_body()
    # Store only the user's own values (merged over what they stored before); defaults are
    # applied on read so future default changes still reach users who never overrode them.
    user.settings = merge_settings(user.settings or {}, body)
    db_session.commit()
    return jsonify(effective_user_settings(user))
