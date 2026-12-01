"""Shared API helpers. FROZEN CONTRACT (owned by the integrator).

Usage inside a blueprint module:

    from flask import Blueprint, request
    from app.api import current_user, api_error, json_body, paginate_args
    bp = Blueprint("items", __name__)

    @bp.get("/items")
    def list_items(): ...
"""
from __future__ import annotations

import importlib
from datetime import datetime
from typing import Any

from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException

from ..db import db_session
from ..models import User


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


def api_error(status: int, code: str, message: str, details: Any = None) -> ApiError:
    """`raise api_error(404, "not_found", "Item not found")`"""
    return ApiError(status, code, message, details)


def current_user() -> User:
    """Resolve the acting user: header X-User-Id, else ?user=<id> query param, else user 1.
    No authentication by design (single-household deployment)."""
    if "current_user" in g:
        return g.current_user
    raw = request.headers.get("X-User-Id") or request.args.get("user")
    user = None
    if raw:
        try:
            user = db_session.get(User, int(raw))
        except ValueError:
            user = None
        if user is None:
            raise api_error(404, "unknown_user", f"No user with id {raw}")
    else:
        user = db_session.query(User).order_by(User.id).first()
    g.current_user = user
    return user


def json_body() -> dict[str, Any]:
    data = request.get_json(silent=True)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise api_error(400, "bad_request", "JSON object body expected")
    return data


def iso(dt: datetime | None) -> str | None:
    """Serialize naive-UTC datetimes as ISO-8601 with Z."""
    return dt.replace(microsecond=0).isoformat() + "Z" if dt else None


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        v = value.replace("Z", "+00:00")
        dt = datetime.fromisoformat(v)
        if dt.tzinfo is not None:
            from datetime import timezone

            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except ValueError:
        raise api_error(400, "bad_request", f"Invalid datetime: {value}")


def media_url(rel_path: str | None) -> str | None:
    return f"/media/{rel_path}" if rel_path else None


def register_api(app: Flask, modules: list[str]) -> None:
    for name in modules:
        mod = importlib.import_module(f"app.api.{name}")
        app.register_blueprint(mod.bp, url_prefix="/api/v1")

    @app.errorhandler(ApiError)
    def _api_error(e: ApiError):
        db_session.rollback()
        body: dict[str, Any] = {"error": {"code": e.code, "message": e.message}}
        if e.details is not None:
            body["error"]["details"] = e.details
        return jsonify(body), e.status

    @app.errorhandler(HTTPException)
    def _http_error(e: HTTPException):
        if request.path.startswith("/api/"):
            code = (e.name or "error").lower().replace(" ", "_")
            return jsonify({"error": {"code": code, "message": e.description}}), e.code
        return e

    @app.errorhandler(Exception)
    def _unhandled(e: Exception):  # pragma: no cover
        db_session.rollback()
        app.logger.exception("Unhandled error")
        if request.path.startswith("/api/"):
            return jsonify({"error": {"code": "internal_error", "message": str(e)}}), 500
        raise e
