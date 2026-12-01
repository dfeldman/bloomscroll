"""Users & per-user settings."""
from __future__ import annotations

import re

from flask import Blueprint, jsonify
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..db import db_session
from ..models import Subscription, User
from ..serializers import SETTINGS_SECTIONS, effective_user_settings, merge_settings, serialize_user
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


def _commit_or_conflict(name: str) -> None:
    """Commit; a concurrent request that took the same name first -> 409, not 500."""
    try:
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
        raise api_error(409, "conflict", f"A user named '{name}' already exists")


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
    _commit_or_conflict(name)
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
    _commit_or_conflict(user.name)
    return jsonify(serialize_user(user))


@bp.delete("/users/<int:user_id>")
def delete_user(user_id: int):
    user = _get_user(user_id)
    if db_session.query(User).count() <= 1:
        raise api_error(400, "bad_request", "Cannot delete the last user")
    from .subscriptions import delete_feed_if_orphaned

    rows = db_session.execute(
        select(Subscription.feed_id, Subscription.custom_image_path).where(Subscription.user_id == user.id)
    ).all()
    db_session.delete(user)
    db_session.flush()
    # Drop feeds nobody subscribes to any more (and their cached media), like DELETE /subscriptions.
    for feed_id in {r.feed_id for r in rows}:
        delete_feed_if_orphaned(feed_id)
    db_session.commit()
    custom = [r.custom_image_path for r in rows if r.custom_image_path]
    if custom:
        try:
            from ..services.images import delete_media

            for p in custom:
                delete_media(p)
        except Exception:  # noqa: BLE001 - best effort
            pass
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
    # Known sections (appearance/reading/podcast) must be objects; null resets one to defaults.
    reset = [k for k in SETTINGS_SECTIONS if k in body and body[k] is None]
    bad = [k for k in SETTINGS_SECTIONS if k in body and body[k] is not None and not isinstance(body[k], dict)]
    if bad:
        raise api_error(400, "bad_request", f"{', '.join(bad)} must be an object or null", {"keys": bad})
    # Store only the user's own values (merged over what they stored before); defaults are
    # applied on read so future default changes still reach users who never overrode them.
    stored = merge_settings(user.settings or {}, {k: v for k, v in body.items() if k not in reset})
    for k in reset:
        stored.pop(k, None)
    user.settings = stored
    db_session.commit()
    return jsonify(effective_user_settings(user))
