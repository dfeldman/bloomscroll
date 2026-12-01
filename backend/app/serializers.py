"""JSON shapes for the HTTP API (see docs/API.md). Owned by BE-API."""
from __future__ import annotations

import copy
from typing import Any, Optional

from .api import iso, media_url
from .models import Collection, Feed, Item, ItemState, Subscription, User

# Mirror of DEFAULT_USER_SETTINGS in frontend/src/api/types.ts and docs/API.md.
DEFAULT_USER_SETTINGS: dict[str, Any] = {
    "appearance": {
        "theme": "auto",
        "auto_light": "daylight",
        "auto_dark": "midnight",
        "accent": None,
        "ui_font": "inter",
        "reading_font": "newsreader",
        "font_scale": 1.0,
        "reading_width": 68,
        "line_height": 1.65,
        "density": "comfortable",
        "radius": "soft",
        "reduce_motion": False,
        "tint_with_artwork": True,
        "custom_themes": [],
    },
    "reading": {
        "default_view": "cards",
        "group_by": "date",
        "hide_read": True,
        "sort": "newest",
        "mark_read_on_open": True,
        "mark_read_on_scroll": True,
        "open_links_in_new_tab": True,
    },
    "podcast": {
        "playback_rate": 1.0,
        "skip_back_seconds": 15,
        "skip_forward_seconds": 30,
        "auto_mark_played": True,
    },
}
SETTINGS_SECTIONS = tuple(DEFAULT_USER_SETTINGS.keys())  # merged one level deep


def merge_settings(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    """Shallow merge; the known sections (appearance/reading/podcast) merge one level deep.
    Unknown keys are preserved verbatim."""
    out = copy.deepcopy(base) if base else {}
    for key, value in (patch or {}).items():
        if key in SETTINGS_SECTIONS and isinstance(value, dict) and isinstance(out.get(key), dict):
            merged = dict(out[key])
            merged.update(copy.deepcopy(value))
            out[key] = merged
        else:
            out[key] = copy.deepcopy(value)
    return out


def effective_user_settings(user: User) -> dict[str, Any]:
    # A known section must stay an object for clients; ignore any non-object stored value.
    stored = {
        k: v for k, v in (user.settings or {}).items()
        if not (k in SETTINGS_SECTIONS and not isinstance(v, dict))
    }
    return merge_settings(DEFAULT_USER_SETTINGS, stored)


# ---------------------------------------------------------------- users / collections

def serialize_user(u: User) -> dict[str, Any]:
    return {"id": u.id, "name": u.name, "avatar_color": u.avatar_color, "created_at": iso(u.created_at)}


def serialize_collection(c: Collection, unread_counts: dict[int, int] | None = None) -> dict[str, Any]:
    return {
        "id": c.id,
        "name": c.name,
        "color": c.color,
        "icon": c.icon,
        "description": c.description,
        "position": c.position,
        "subscription_ids": sorted(s.id for s in c.subscriptions),
        "unread_count": (unread_counts or {}).get(c.id, 0),
        "created_at": iso(c.created_at),
    }


# ---------------------------------------------------------------- subscriptions

def subscription_title(sub: Subscription) -> str:
    return sub.custom_title or sub.feed.title or sub.feed.url


def subscription_image_url(sub: Subscription) -> Optional[str]:
    feed = sub.feed
    return (
        media_url(sub.custom_image_path)
        or media_url(feed.image_path)
        or feed.image_remote_url
        or media_url(feed.favicon_path)
    )


def subscription_image_color(sub: Subscription) -> Optional[str]:
    if sub.custom_image_path:
        return sub.custom_image_color or sub.feed.image_color
    return sub.feed.image_color


def serialize_subscription(sub: Subscription, unread: int = 0, total: int = 0) -> dict[str, Any]:
    feed: Feed = sub.feed
    return {
        "id": sub.id,
        "feed_id": feed.id,
        "title": subscription_title(sub),
        "custom_title": sub.custom_title,
        "feed_title": feed.title,
        "url": feed.url,
        "site_url": feed.site_url,
        "description": feed.description,
        "author": feed.author,
        "language": feed.language,
        "kind": feed.kind or "article",
        "format": feed.format,
        "image_url": subscription_image_url(sub),
        "image_color": subscription_image_color(sub),
        "favicon_url": media_url(feed.favicon_path),
        "has_custom_image": bool(sub.custom_image_path),
        "collection_ids": sorted(c.id for c in sub.collections),
        "position": sub.position,
        "prefs": sub.prefs or {},
        "unread_count": unread,
        "total_count": total,
        "last_fetched_at": iso(feed.last_fetched_at),
        "last_success_at": iso(feed.last_success_at),
        "last_error": feed.last_error,
        "error_count": feed.error_count or 0,
        "next_fetch_at": iso(feed.next_fetch_at),
        "fetch_interval_minutes": feed.fetch_interval_minutes,
        "retention_days": feed.retention_days,
        "created_at": iso(sub.created_at),
    }


# ---------------------------------------------------------------- items

def reading_minutes(item: Item, kind: str) -> int:
    if kind == "podcast":
        return round((item.duration_seconds or 0) / 60)
    return max(1, round((item.word_count or 0) / 230))


def serialize_enclosure(item: Item) -> Optional[dict[str, Any]]:
    if not item.enclosure_url:
        return None
    return {
        "url": item.enclosure_url,
        "type": item.enclosure_type,
        "length": item.enclosure_length,
        "duration_seconds": item.duration_seconds,
        "episode_number": item.episode_number,
        "season_number": item.season_number,
    }


def serialize_item(
    item: Item,
    sub: Subscription,
    state: Optional[ItemState],
    *,
    include_content: bool = False,
    detail: bool = False,
) -> dict[str, Any]:
    feed = item.feed
    kind = feed.kind or "article"
    out: dict[str, Any] = {
        "id": item.id,
        "subscription_id": sub.id,
        "feed_id": item.feed_id,
        "feed_title": subscription_title(sub),
        "feed_image_url": subscription_image_url(sub),
        "feed_image_color": subscription_image_color(sub),
        "kind": kind,
        "title": item.title,
        "url": item.url,
        "author": item.author,
        "excerpt": item.excerpt,
        "image_url": media_url(item.image_path) or item.image_remote_url,
        "image_color": item.image_color,
        "published_at": iso(item.published_at),
        "created_at": iso(item.created_at),
        "word_count": item.word_count or 0,
        "reading_minutes": reading_minutes(item, kind),
        "read": bool(state.read) if state else False,
        "starred": bool(state.starred) if state else False,
        "enclosure": serialize_enclosure(item),
        "playback_position": (state.playback_position or 0) if state else 0,
        "playback_completed": bool(state.playback_completed) if state else False,
        "tags": [{"name": t.tag.name, "source": t.source} for t in item.tags],
        "ai_summary": item.ai_summary,
    }
    if include_content or detail:
        out["content_html"] = item.content_html or ""
    if detail:
        out["ai_summary_model"] = item.ai_summary_model
        out["ai_summary_at"] = iso(item.ai_summary_at)
    return out
