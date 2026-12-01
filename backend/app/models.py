"""BloomScroll data model.  FROZEN CONTRACT — do not rename tables/columns without
updating docs/API.md and frontend/src/api/types.ts.

Design:
  * Feeds and Items are global and deduplicated (one fetch per URL, shared by users).
  * Per-user data lives in Subscription, Collection, ItemState and User.settings.
  * Collections <-> Subscriptions is many-to-many (subscription_collections).
  * Tags are global on items (from the feed's <category> elements, or AI-generated).
  * Unread == no ItemState row for (user, item) OR ItemState.read is False.
  * All datetimes are naive UTC (datetime.utcnow-equivalent); serialize as ISO-8601 with 'Z'.
  * Image paths (*_image_path / image_path) are RELATIVE to the media dir
    (config MEDIA_DIR) and are served at /media/<path>.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Column,
    Table,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    avatar_color: Mapped[str] = mapped_column(String(16), default="#e8590c")
    # Free-form per-user preferences; shape documented as UserSettings in docs/API.md
    settings: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    collections: Mapped[list["Collection"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="user", cascade="all, delete-orphan")


subscription_collections = Table(
    "subscription_collections",
    Base.metadata,
    Column("subscription_id", ForeignKey("subscriptions.id", ondelete="CASCADE"), primary_key=True),
    Column("collection_id", ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True),
)


class Collection(Base):
    """A user's named group of subscriptions. MANY-TO-MANY: a subscription can be in
    any number of collections (or none)."""

    __tablename__ = "collections"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    color: Mapped[Optional[str]] = mapped_column(String(16))  # hex, e.g. "#5b7cfa"
    icon: Mapped[Optional[str]] = mapped_column(String(48))  # lucide icon name, e.g. "newspaper"
    position: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    description: Mapped[Optional[str]] = mapped_column(Text)

    user: Mapped[User] = relationship(back_populates="collections")
    subscriptions: Mapped[list["Subscription"]] = relationship(
        secondary=subscription_collections, back_populates="collections"
    )


class Feed(Base):
    __tablename__ = "feeds"

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(String(2048), unique=True)  # the feed document URL
    site_url: Mapped[Optional[str]] = mapped_column(String(2048))
    title: Mapped[Optional[str]] = mapped_column(String(512))
    description: Mapped[Optional[str]] = mapped_column(Text)
    author: Mapped[Optional[str]] = mapped_column(String(512))
    language: Mapped[Optional[str]] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(16), default="article")  # 'article' | 'podcast'
    format: Mapped[Optional[str]] = mapped_column(String(32))  # e.g. 'rss20', 'atom10' (feedparser.version)

    image_remote_url: Mapped[Optional[str]] = mapped_column(String(2048))
    image_path: Mapped[Optional[str]] = mapped_column(String(512))  # cached locally, relative to MEDIA_DIR
    image_color: Mapped[Optional[str]] = mapped_column(String(16))  # dominant colour hex of the image
    favicon_path: Mapped[Optional[str]] = mapped_column(String(512))

    # Fetch bookkeeping
    etag: Mapped[Optional[str]] = mapped_column(String(512))
    last_modified: Mapped[Optional[str]] = mapped_column(String(128))
    last_fetched_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    last_success_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    last_error: Mapped[Optional[str]] = mapped_column(Text)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    next_fetch_at: Mapped[Optional[datetime]] = mapped_column(DateTime, index=True)
    fetch_interval_minutes: Mapped[Optional[int]] = mapped_column(Integer)  # None => global default
    retention_days: Mapped[Optional[int]] = mapped_column(Integer)  # None => global default; 0 => never expire

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    items: Mapped[list["Item"]] = relationship(back_populates="feed", cascade="all, delete-orphan")
    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="feed", cascade="all, delete-orphan")


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (UniqueConstraint("user_id", "feed_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    feed_id: Mapped[int] = mapped_column(ForeignKey("feeds.id", ondelete="CASCADE"), index=True)
    custom_title: Mapped[Optional[str]] = mapped_column(String(512))
    custom_image_path: Mapped[Optional[str]] = mapped_column(String(512))  # user-uploaded artwork
    custom_image_color: Mapped[Optional[str]] = mapped_column(String(16))
    position: Mapped[int] = mapped_column(Integer, default=0)
    # per-user view prefs for this subscription, e.g. {"view": "magazine", "open_original": false}
    prefs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User] = relationship(back_populates="subscriptions")
    feed: Mapped[Feed] = relationship(back_populates="subscriptions")
    collections: Mapped[list[Collection]] = relationship(
        secondary=subscription_collections, back_populates="subscriptions"
    )


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (
        UniqueConstraint("feed_id", "guid"),
        Index("ix_items_feed_published", "feed_id", "published_at"),
        Index("ix_items_published", "published_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    feed_id: Mapped[int] = mapped_column(ForeignKey("feeds.id", ondelete="CASCADE"))
    guid: Mapped[str] = mapped_column(String(2048))  # entry id, else link, else sha1(title+published)
    url: Mapped[Optional[str]] = mapped_column(String(2048))
    title: Mapped[Optional[str]] = mapped_column(String(1024))
    author: Mapped[Optional[str]] = mapped_column(String(512))

    content_html: Mapped[Optional[str]] = mapped_column(Text)  # SANITIZED (nh3) full content
    excerpt: Mapped[Optional[str]] = mapped_column(Text)  # plain text, <= ~320 chars
    word_count: Mapped[int] = mapped_column(Integer, default=0)

    image_remote_url: Mapped[Optional[str]] = mapped_column(String(2048))
    image_path: Mapped[Optional[str]] = mapped_column(String(512))  # cached thumbnail/hero, relative to MEDIA_DIR
    image_color: Mapped[Optional[str]] = mapped_column(String(16))

    published_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)  # falls back to fetch time
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)  # first seen

    # Podcast / media enclosure (first audio/video enclosure only)
    enclosure_url: Mapped[Optional[str]] = mapped_column(String(2048))
    enclosure_type: Mapped[Optional[str]] = mapped_column(String(128))
    enclosure_length: Mapped[Optional[int]] = mapped_column(Integer)  # bytes
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer)  # itunes:duration
    episode_number: Mapped[Optional[int]] = mapped_column(Integer)
    season_number: Mapped[Optional[int]] = mapped_column(Integer)

    # AI processing. status: None (not processed) | 'pending' | 'done' | 'error' | 'skipped'
    ai_tags_status: Mapped[Optional[str]] = mapped_column(String(16), index=True)
    ai_summary: Mapped[Optional[str]] = mapped_column(Text)
    ai_summary_model: Mapped[Optional[str]] = mapped_column(String(128))
    ai_summary_status: Mapped[Optional[str]] = mapped_column(String(16))
    ai_summary_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    feed: Mapped[Feed] = relationship(back_populates="items")
    states: Mapped[list["ItemState"]] = relationship(back_populates="item", cascade="all, delete-orphan")
    tags: Mapped[list["ItemTag"]] = relationship(back_populates="item", cascade="all, delete-orphan")


class ItemState(Base):
    __tablename__ = "item_states"
    __table_args__ = (Index("ix_item_states_user_read", "user_id", "read"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), primary_key=True)
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    starred: Mapped[bool] = mapped_column(Boolean, default=False)
    starred_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    playback_position: Mapped[float] = mapped_column(Float, default=0.0)  # seconds
    playback_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    item: Mapped[Item] = relationship(back_populates="states")


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)  # normalized: lowercase, trimmed, spaces->'-'
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ItemTag(Base):
    __tablename__ = "item_tags"

    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), primary_key=True)
    tag_id: Mapped[int] = mapped_column(ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True)
    source: Mapped[str] = mapped_column(String(8), default="feed")  # 'feed' | 'ai'
    confidence: Mapped[Optional[float]] = mapped_column(Float)

    item: Mapped[Item] = relationship(back_populates="tags")
    tag: Mapped[Tag] = relationship()


class ExpiredGuid(Base):
    """Tombstones so expired items are not re-imported on the next fetch."""

    __tablename__ = "expired_guids"

    feed_id: Mapped[int] = mapped_column(ForeignKey("feeds.id", ondelete="CASCADE"), primary_key=True)
    guid: Mapped[str] = mapped_column(String(2048), primary_key=True)
    expired_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Setting(Base):
    """Global (system-wide) key/value settings. Keys documented as SystemSettings in docs/API.md."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
