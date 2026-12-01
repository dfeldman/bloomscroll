"""Tags visible to the acting user."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..db import db_session
from ..queries import tag_counts
from . import api_error, current_user

bp = Blueprint("tags", __name__)


@bp.get("/tags")
def list_tags():
    user = current_user()
    try:
        limit = int(request.args.get("limit") or 100)
    except ValueError:
        raise api_error(400, "bad_request", "limit must be an integer")
    limit = max(1, min(limit, 1000))
    q = (request.args.get("q") or "").strip() or None
    rows = tag_counts(db_session, user.id, limit=limit, q=q)
    return jsonify([{"name": name, "count": n} for name, n in rows])
