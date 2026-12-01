"""System status & global settings."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from flask import Blueprint, current_app, jsonify
from sqlalchemy import func, select

from ..config import Config
from ..db import db_session, get_engine
from ..models import Feed, Item, User
from ..settings import get_system_settings, update_system_settings
from . import api_error, iso, json_body

bp = Blueprint("system", __name__)

VERSION = "1.0.0"
MASK = "••••"
# Integer settings for which 0 is meaningless (retention_days / min_items_per_feed may be 0).
MIN_ONE = {"default_fetch_interval_minutes", "max_concurrent_fetches", "ai_max_tags_per_item"}


def mask_key(key: str | None) -> str:
    if not key:
        return ""
    return MASK + key[-4:]


def public_settings() -> dict:
    s = get_system_settings(db_session)
    s["ai_api_key"] = mask_key(s.get("ai_api_key"))
    return s


def _validate(key: str, value):
    default = Config.DEFAULT_SYSTEM_SETTINGS[key]
    if isinstance(default, bool):
        ok = isinstance(value, bool)
    elif isinstance(default, int):
        ok = isinstance(value, int) and not isinstance(value, bool) and value >= (1 if key in MIN_ONE else 0)
    elif isinstance(default, float):
        ok = isinstance(value, (int, float)) and not isinstance(value, bool)
    elif isinstance(default, str):
        ok = isinstance(value, str)
    else:  # pragma: no cover
        ok = True
    if not ok:
        raise api_error(400, "bad_request", f"Invalid value for {key}", {"key": key})
    return value.strip() if isinstance(value, str) else value


def _dir_size(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def _db_bytes() -> int:
    try:
        db_path = get_engine().url.database
    except Exception:  # noqa: BLE001
        return 0
    if not db_path or db_path == ":memory:":
        return 0
    total = 0
    for suffix in ("", "-wal", "-shm"):
        try:
            total += os.path.getsize(db_path + suffix)
        except OSError:
            pass
    return total


def _iso_any(v):
    if isinstance(v, datetime):
        return iso(v if v.tzinfo is None else v.astimezone(timezone.utc).replace(tzinfo=None))
    return v


def _scheduler_status() -> dict:
    try:
        from ..services.scheduler import scheduler_status

        st = scheduler_status() or {}
    except (ImportError, AttributeError):
        st = {}
    return st


@bp.get("/system/status")
def status():
    st = _scheduler_status()
    return jsonify(
        {
            "version": VERSION,
            "scheduler_running": bool(st.get("running")),
            "feeds_total": db_session.execute(select(func.count(Feed.id))).scalar_one(),
            "items_total": db_session.execute(select(func.count(Item.id))).scalar_one(),
            "users_total": db_session.execute(select(func.count(User.id))).scalar_one(),
            "last_refresh_at": _iso_any(st.get("last_refresh_at")),
            "last_expiry_at": _iso_any(st.get("last_expiry_at")),
            "next_refresh_at": _iso_any(st.get("next_refresh_at")),
            "media_bytes": _dir_size(Path(current_app.config["MEDIA_DIR"])),
            "db_bytes": _db_bytes(),
        }
    )


@bp.get("/system/settings")
def get_settings():
    return jsonify(public_settings())


@bp.patch("/system/settings")
def patch_settings():
    body = json_body()
    unknown = [k for k in body if k not in Config.DEFAULT_SYSTEM_SETTINGS]
    if unknown:
        raise api_error(400, "bad_request", f"Unknown setting(s): {', '.join(unknown)}", {"keys": unknown})
    patch = {}
    for key, value in body.items():
        if key == "ai_api_key":
            if value is None:
                value = ""
            if isinstance(value, str) and value.startswith(MASK):
                continue  # masked echo: keep the stored key
        patch[key] = _validate(key, value)
    update_system_settings(db_session, patch)
    db_session.commit()
    return jsonify(public_settings())


@bp.post("/system/refresh-all")
def refresh_all():
    from ..services.fetcher import refresh_feeds_async

    queued = refresh_feeds_async(None)
    return jsonify({"queued": int(queued or 0)})


@bp.post("/system/expire")
def expire():
    from ..services.expiry import expire_items

    deleted = expire_items(db_session)
    db_session.commit()
    return jsonify({"deleted": int(deleted or 0)})


@bp.get("/system/health")
def health():
    return jsonify({"ok": True})
