"""AI endpoints (BE-AI). Mounted under /api/v1 by app.api.register_api."""
from __future__ import annotations

from flask import Blueprint, jsonify

from ..db import db_session
from ..services import ai as ai_service
from . import api_error, current_user, json_body

bp = Blueprint("ai", __name__)


@bp.get("/ai/status")
def ai_status():
    return jsonify(ai_service.ai_status(db_session))


@bp.post("/ai/test")
def ai_test():
    body = json_body()
    overrides = {}
    for key in ("base_url", "api_key", "model"):
        val = body.get(key)
        if val is not None and not isinstance(val, str):
            raise api_error(400, "bad_request", f"'{key}' must be a string")
        if val:
            overrides[key] = val
    return jsonify(ai_service.run_connection_test(db_session, overrides))


@bp.post("/ai/tag-backlog")
def ai_tag_backlog():
    body = json_body()
    limit = body.get("limit", 50)
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        raise api_error(400, "bad_request", "'limit' must be an integer")
    if limit < 1:
        raise api_error(400, "bad_request", "'limit' must be positive")
    # The backlog runs on its own background sessions; release the request session first.
    db_session.commit()
    try:
        queued = ai_service.queue_tag_backlog(limit)
    except ai_service.AIDisabled as e:
        raise api_error(409, "ai_disabled", str(e))
    return jsonify({"queued": queued})


@bp.post("/ai/organize")
def ai_organize():
    body = json_body()
    apply = bool(body.get("apply", False))
    user = current_user()
    try:
        suggestions = ai_service.organize(db_session, user, apply=apply)
    except ai_service.AIDisabled as e:
        raise api_error(409, "ai_disabled", str(e))
    except ai_service.AIError as e:
        raise api_error(502, "ai_error", str(e))
    if apply:
        db_session.commit()
    return jsonify({"suggestions": suggestions, "applied": apply})
