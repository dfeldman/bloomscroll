"""Import / export endpoints (OPML, CSV, EPUB, static HTML digest)."""
from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, Response, jsonify, request

from ..db import db_session
from ..models import ItemState
from . import api_error, current_user, parse_iso

bp = Blueprint("exports", __name__)


def _download(body: str | bytes, mimetype: str, filename: str) -> Response:
    resp = Response(body, mimetype=mimetype)
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _int_arg(name: str, default: int | None = None, *, minimum: int | None = None) -> int | None:
    raw = request.args.get(name)
    if raw is None or raw == "":
        return default
    try:
        v = int(raw)
    except ValueError:
        raise api_error(400, "bad_request", f"'{name}' must be an integer")
    if minimum is not None and v < minimum:
        raise api_error(400, "bad_request", f"'{name}' must be >= {minimum}")
    return v


def _int_list_arg(name: str) -> list[int] | None:
    raw = (request.args.get(name) or "").strip()
    if not raw:
        return None
    try:
        return [int(x) for x in raw.split(",") if x.strip()]
    except ValueError:
        raise api_error(400, "bad_request", f"'{name}' must be a comma-separated list of integers")


def _bool_arg(name: str) -> bool:
    return (request.args.get(name) or "").strip().lower() in ("1", "true", "yes", "on")


def _tz():
    """Optional `tz` query param (IANA name, e.g. America/Chicago) for human dates in export
    titles and filenames. Default: the server's local zone (TZ env), not UTC."""
    name = (request.args.get("tz") or "").strip()
    if not name:
        return None
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(name)
    except Exception:  # ZoneInfoNotFoundError, ValueError for malformed keys
        raise api_error(400, "bad_request", f"Unknown time zone: {name}")


def _today(tz=None) -> str:
    return (datetime.now(tz) if tz is not None else datetime.now()).strftime("%Y-%m-%d")


@bp.get("/export/opml")
def export_opml_route():
    from ..services.opml import export_opml

    return _download(export_opml(db_session, current_user()), "text/x-opml",
                     "bloomscroll-subscriptions.opml")


@bp.get("/export/csv")
def export_csv_route():
    from ..services.csv_export import export_csv

    return _download(export_csv(db_session, current_user()), "text/csv",
                     "bloomscroll-subscriptions.csv")


@bp.post("/import/opml")
def import_opml_route():
    from ..services.opml import OPMLParseError, import_opml

    user = current_user()
    f = request.files.get("file")
    if f is None:
        raise api_error(400, "bad_request", "Upload an OPML file in the multipart field 'file'")
    data = f.read()
    try:
        result = import_opml(db_session, user, data)
    except OPMLParseError as e:
        raise api_error(400, "bad_request", str(e))
    return jsonify(result)


@bp.get("/export/ebook")
def export_ebook_route():
    from ..services.ebook import build_epub

    user = current_user()
    kind = request.args.get("kind") or None
    if kind and kind not in ("article", "podcast"):
        raise api_error(400, "bad_request", "'kind' must be 'article' or 'podcast'")
    limit = _int_arg("limit", 200, minimum=1)
    limit = min(limit or 200, 1000)
    tz = _tz()
    data, item_ids = build_epub(
        db_session, user,
        subscription_id=_int_arg("subscription_id"),
        collection_id=_int_arg("collection_id"),
        kind=kind, limit=limit, title=request.args.get("title") or None, tz=tz,
    )
    if not item_ids:
        raise api_error(404, "nothing_to_export", "There are no unread items to export")
    if _bool_arg("mark_read"):
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        for iid in item_ids:
            st = db_session.get(ItemState, (user.id, iid))
            if st is None:
                db_session.add(ItemState(user_id=user.id, item_id=iid, read=True, read_at=now))
            elif not st.read:
                st.read, st.read_at = True, now
        db_session.commit()
    resp = _download(data, "application/epub+zip", f"bloomscroll-unread-{_today(tz)}.epub")
    resp.headers["X-Item-Count"] = str(len(item_ids))
    return resp


@bp.get("/export/digest")
def export_digest_route():
    from ..services.digest import build_digest_html

    user = current_user()
    theme = (request.args.get("theme") or "auto").lower()
    if theme not in ("light", "dark", "auto"):
        raise api_error(400, "bad_request", "'theme' must be light, dark or auto")
    tz = _tz()
    html = build_digest_html(
        db_session, user,
        collection_ids=_int_list_arg("collection_ids"),
        subscription_ids=_int_list_arg("subscription_ids"),
        since=parse_iso(request.args.get("since")),
        title=request.args.get("title") or None,
        theme=theme, tz=tz,
    )
    return _download(html, "text/html", f"bloomscroll-digest-{_today(tz)}.html")
