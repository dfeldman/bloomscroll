"""Subscriptions (a user's view of a global Feed) + feed discovery."""
from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload

from ..db import db_session
from ..models import Collection, Feed, Item, ItemState, Subscription
from ..queries import total_counts_by_subscription, unread_counts_by_subscription, unread_predicate
from ..serializers import serialize_subscription
from . import api_error, current_user, json_body


def _reschedule(feed: Feed) -> None:
    """Apply a changed refresh interval right away instead of after the next scheduled fetch."""
    from datetime import timedelta

    from ..models import utcnow
    from ..settings import get_system_setting

    minutes = feed.fetch_interval_minutes or int(get_system_setting(db_session, "default_fetch_interval_minutes") or 60)
    due = (feed.last_fetched_at or utcnow()) + timedelta(minutes=minutes)
    if feed.error_count == 0:  # leave error backoff alone
        feed.next_fetch_at = max(due, utcnow())

bp = Blueprint("subscriptions", __name__)


# ---------------------------------------------------------------- helpers

def _sub_query(user_id: int):
    return (
        select(Subscription)
        .where(Subscription.user_id == user_id)
        .options(joinedload(Subscription.feed), selectinload(Subscription.collections))
    )


def _get_sub(user_id: int, sub_id: int) -> Subscription:
    sub = db_session.execute(_sub_query(user_id).where(Subscription.id == sub_id)).unique().scalar_one_or_none()
    if sub is None:
        raise api_error(404, "not_found", "Subscription not found")
    return sub


def _one(sub: Subscription):
    """Serialize a single subscription with its counts (one small aggregate query)."""
    uid = sub.user_id
    total, unread = db_session.execute(
        select(func.count(Item.id), func.count(Item.id).filter(unread_predicate()))
        .select_from(Item)
        .outerjoin(ItemState, (ItemState.item_id == Item.id) & (ItemState.user_id == uid))
        .where(Item.feed_id == sub.feed_id)
    ).one()
    return serialize_subscription(sub, unread or 0, total or 0)


def _user_collections(user_id: int, ids) -> list[Collection]:
    if not isinstance(ids, list) or not all(isinstance(x, int) and not isinstance(x, bool) for x in ids):
        raise api_error(400, "bad_request", "collection_ids must be an array of integers")
    ids = list(dict.fromkeys(ids))
    if not ids:
        return []
    cols = db_session.execute(
        select(Collection).where(Collection.user_id == user_id, Collection.id.in_(ids))
    ).scalars().all()
    missing = sorted(set(ids) - {c.id for c in cols})
    if missing:
        raise api_error(400, "bad_request", "Unknown collection id(s)", {"collection_ids": missing})
    return list(cols)


def _opt_int(body: dict, key: str, minimum: int):
    v = body[key]
    if v is None:
        return None
    if not isinstance(v, int) or isinstance(v, bool) or v < minimum:
        raise api_error(400, "bad_request", f"{key} must be an integer >= {minimum} or null")
    return v


def _delete_feed_media(feed_id: int) -> None:
    try:
        from ..services.images import delete_media
    except ImportError:  # pragma: no cover - service not yet available
        return
    feed = db_session.get(Feed, feed_id)
    paths = [feed.image_path, feed.favicon_path] if feed else []
    paths += list(
        db_session.execute(
            select(Item.image_path).where(Item.feed_id == feed_id, Item.image_path.is_not(None))
        ).scalars()
    )
    for p in paths:
        if p:
            try:
                delete_media(p)
            except Exception:  # noqa: BLE001
                current_app.logger.warning("could not delete media %s", p)


def delete_feed_if_orphaned(feed_id: int) -> bool:
    """Delete a Feed (and, via FK cascades, its items/states/tags) if nobody subscribes."""
    remaining = db_session.execute(
        select(func.count(Subscription.id)).where(Subscription.feed_id == feed_id)
    ).scalar_one()
    if remaining:
        return False
    _delete_feed_media(feed_id)
    db_session.execute(delete(Feed).where(Feed.id == feed_id))
    return True


def _subscribe(user_id: int, url: str, title, collections, ensure_feed) -> Subscription:
    feed = ensure_feed(db_session, url, title=title)

    dup = db_session.execute(
        select(Subscription.id).where(Subscription.user_id == user_id, Subscription.feed_id == feed.id)
    ).first()
    if dup:
        db_session.commit()  # keep whatever the fetch refreshed
        raise api_error(409, "conflict", "You are already subscribed to this feed", {"subscription_id": dup[0]})

    max_pos = db_session.execute(
        select(func.max(Subscription.position)).where(Subscription.user_id == user_id)
    ).scalar()
    sub = Subscription(
        user_id=user_id,
        feed_id=feed.id,
        position=(max_pos + 1) if max_pos is not None else 0,
        prefs={},
        custom_title=title if title and title != feed.title else None,
    )
    sub.feed = feed
    sub.collections = collections
    db_session.add(sub)
    db_session.commit()
    return sub


# ---------------------------------------------------------------- discovery

@bp.post("/discover")
def discover():
    url = (json_body().get("url") or "").strip()
    if not url:
        raise api_error(400, "bad_request", "url is required")
    from ..services import discovery

    try:
        feeds = discovery.discover_feeds(url)
    except Exception as e:  # noqa: BLE001 - discovery is network-bound
        raise api_error(422, "fetch_failed", f"Could not discover feeds: {e}")
    return jsonify({"feeds": feeds or []})


# ---------------------------------------------------------------- CRUD

@bp.get("/subscriptions")
def list_subscriptions():
    user = current_user()
    subs = db_session.execute(
        _sub_query(user.id).order_by(Subscription.position, Subscription.id)
    ).unique().scalars().all()
    unread = unread_counts_by_subscription(db_session, user.id)
    total = total_counts_by_subscription(db_session, user.id)
    return jsonify([serialize_subscription(s, unread.get(s.id, 0), total.get(s.id, 0)) for s in subs])


@bp.post("/subscriptions")
def create_subscription():
    user = current_user()
    body = json_body()
    url = body.get("url")
    if not isinstance(url, str) or not url.strip():
        raise api_error(400, "bad_request", "url is required")
    url = url.strip()
    title = body.get("title")
    if title is not None and not isinstance(title, str):
        raise api_error(400, "bad_request", "title must be a string")
    title = (title or "").strip() or None
    collections = _user_collections(user.id, body.get("collection_ids") or [])

    # Cheap early conflict check before any network work.
    existing = db_session.execute(
        select(Subscription.id).join(Feed).where(Subscription.user_id == user.id, Feed.url == url)
    ).first()
    if existing:
        raise api_error(409, "conflict", "You are already subscribed to this feed", {"subscription_id": existing[0]})

    from ..services.fetcher import FetchError, ensure_feed

    # Two attempts: a concurrent request (double-click, or another user subscribing to the
    # same new URL) can win the race to INSERT the Feed or the Subscription. The loser gets an
    # IntegrityError; after a rollback the retry reuses the winner's Feed (or reports 409).
    for attempt in (1, 2):
        try:
            sub = _subscribe(user.id, url, title, collections, ensure_feed)
            break
        except FetchError as e:
            db_session.rollback()
            raise api_error(422, "fetch_failed", str(e) or "No feed found at that URL")
        except IntegrityError:
            db_session.rollback()
            if attempt == 2:
                raise api_error(409, "conflict", "You are already subscribed to this feed")
            collections = _user_collections(user.id, [c.id for c in collections])
    return jsonify(_one(sub)), 201


@bp.get("/subscriptions/<int:sub_id>")
def get_subscription(sub_id: int):
    return jsonify(_one(_get_sub(current_user().id, sub_id)))


@bp.patch("/subscriptions/<int:sub_id>")
def update_subscription(sub_id: int):
    user = current_user()
    sub = _get_sub(user.id, sub_id)
    body = json_body()
    if "custom_title" in body:
        t = body["custom_title"]
        if t is not None and not isinstance(t, str):
            raise api_error(400, "bad_request", "custom_title must be a string or null")
        sub.custom_title = (t or "").strip()[:512] or None
    if "collection_ids" in body:
        sub.collections = _user_collections(user.id, body["collection_ids"] or [])
    if "position" in body:
        p = body["position"]
        if not isinstance(p, int) or isinstance(p, bool):
            raise api_error(400, "bad_request", "position must be an integer")
        sub.position = p
    if "prefs" in body:
        prefs = body["prefs"]
        if prefs is not None and not isinstance(prefs, dict):
            raise api_error(400, "bad_request", "prefs must be an object")
        sub.prefs = dict(prefs or {})
    if "fetch_interval_minutes" in body:
        sub.feed.fetch_interval_minutes = _opt_int(body, "fetch_interval_minutes", 1)
        _reschedule(sub.feed)
    if "retention_days" in body:
        sub.feed.retention_days = _opt_int(body, "retention_days", 0)
    db_session.commit()
    return jsonify(_one(sub))


@bp.delete("/subscriptions/<int:sub_id>")
def delete_subscription(sub_id: int):
    user = current_user()
    sub = _get_sub(user.id, sub_id)
    feed_id = sub.feed_id
    custom = sub.custom_image_path
    db_session.delete(sub)
    db_session.flush()
    if custom:
        try:
            from ..services.images import delete_media

            delete_media(custom)
        except Exception:  # noqa: BLE001
            pass
    delete_feed_if_orphaned(feed_id)
    db_session.commit()
    return "", 204


@bp.post("/subscriptions/<int:sub_id>/refresh")
def refresh_subscription(sub_id: int):
    user = current_user()
    sub = _get_sub(user.id, sub_id)
    from ..services.fetcher import refresh_feed

    refresh_feed(db_session, sub.feed, force=True)
    db_session.commit()
    return jsonify(_one(sub))


@bp.post("/subscriptions/<int:sub_id>/image")
def upload_image(sub_id: int):
    user = current_user()
    sub = _get_sub(user.id, sub_id)
    file = request.files.get("file")
    if file is None or not file.filename:
        raise api_error(400, "bad_request", "multipart field 'file' is required")
    from ..services.images import delete_media, save_uploaded_image

    try:
        cached = save_uploaded_image(file)
    except ValueError as e:
        raise api_error(400, "bad_request", str(e) or "Invalid image")
    old = sub.custom_image_path
    sub.custom_image_path = cached.path
    sub.custom_image_color = cached.color
    db_session.commit()
    if old and old != cached.path:
        delete_media(old)
    return jsonify(_one(sub))


@bp.delete("/subscriptions/<int:sub_id>/image")
def delete_image(sub_id: int):
    user = current_user()
    sub = _get_sub(user.id, sub_id)
    old = sub.custom_image_path
    sub.custom_image_path = None
    sub.custom_image_color = None
    db_session.commit()
    if old:
        from ..services.images import delete_media

        delete_media(old)
    return jsonify(_one(sub))


@bp.post("/subscriptions/<int:sub_id>/suggest-collections")
def suggest_collections(sub_id: int):
    user = current_user()
    sub = _get_sub(user.id, sub_id)
    from ..services import ai

    try:
        suggestions = ai.suggest_collections(db_session, user, sub)
    except ai.AIDisabled as e:
        raise api_error(409, "ai_disabled", str(e) or "AI features are disabled")
    except ai.AIError as e:
        raise api_error(502, "ai_error", str(e) or "AI request failed")
    db_session.commit()
    return jsonify({"suggestions": suggestions or []})
