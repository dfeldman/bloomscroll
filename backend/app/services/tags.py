"""Tag normalisation and attachment (global tags on items)."""
from __future__ import annotations

import html
import logging
import re
import unicodedata

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import Item, ItemTag, Tag

log = logging.getLogger(__name__)

MAX_TAG_LEN = 48

# Tags that carry no information (WordPress defaults, feed plumbing, ...)
_JUNK = {
    "uncategorized", "uncategorised", "general", "misc", "miscellaneous", "other", "others",
    "none", "null", "undefined", "default", "blog", "post", "posts", "news-item", "article",
    "articles", "feed", "rss", "featured", "home", "homepage", "untagged", "all", "main",
    "podcast", "podcasts", "episode", "episodes", "-", "--",
}

_WS = re.compile(r"[\s_]+")
_BAD = re.compile(r"[^\w\-+.#&']", re.UNICODE)
_DASHES = re.compile(r"-{2,}")


def normalize_tag(name: str) -> str | None:
    """lowercase, trim, collapse whitespace to '-', max 48 chars, drop junk."""
    if name is None:
        return None
    if not isinstance(name, str):
        name = str(name)
    s = html.unescape(name)
    s = unicodedata.normalize("NFKC", s).strip().lower()
    if not s:
        return None
    # Hierarchical categories like "Tech/AI" or "Tech > AI": keep the most specific part.
    for sep in (" > ", ">", " / ", "/", "|", "»"):
        if sep in s:
            parts = [p.strip() for p in s.split(sep) if p.strip()]
            if parts:
                s = parts[-1]
            break
    s = _WS.sub("-", s)
    s = _BAD.sub("", s)
    s = _DASHES.sub("-", s).strip("-.'")
    if not s:
        return None
    if len(s) > MAX_TAG_LEN:
        cut = s[:MAX_TAG_LEN]
        if "-" in cut[MAX_TAG_LEN // 2:]:
            cut = cut[: cut.rfind("-")]
        s = cut.strip("-")
    if s in _JUNK:
        return None
    # pure numbers / urls / ids are junk
    if s.isdigit() or s.startswith(("http", "www.")) or len(s) < 2 and not s.isalnum():
        return None
    if re.fullmatch(r"[0-9a-f]{16,}", s):
        return None
    return s


def _get_or_create_tag(session: Session, name: str) -> Tag:
    tag = session.execute(select(Tag).where(Tag.name == name)).scalar_one_or_none()
    if tag is not None:
        return tag
    dialect = session.get_bind().dialect.name
    if dialect == "sqlite":
        session.execute(sqlite_insert(Tag).values(name=name).on_conflict_do_nothing(index_elements=["name"]))
        tag = session.execute(select(Tag).where(Tag.name == name)).scalar_one()
        return tag
    # Generic fallback with a savepoint
    try:
        with session.begin_nested():
            tag = Tag(name=name)
            session.add(tag)
        return tag
    except IntegrityError:
        return session.execute(select(Tag).where(Tag.name == name)).scalar_one()


def attach_tags(session: Session, item: Item, names: list[str], source: str,
                confidence: float | None = None) -> list[str]:
    """Attach normalized tags to an item. Returns the normalized names that are attached
    (newly or already). Existing links keep their source unless upgrading feed -> ai is
    not desired: an existing link is left untouched."""
    if item.id is None:
        session.flush()
    seen: list[str] = []
    for raw in names or []:
        n = normalize_tag(raw)
        if n and n not in seen:
            seen.append(n)
    if not seen:
        return []
    existing = {
        row[0]
        for row in session.execute(
            select(Tag.name).join(ItemTag, ItemTag.tag_id == Tag.id).where(ItemTag.item_id == item.id)
        )
    }
    # Pending (unflushed) ItemTags on this item
    if "tags" in item.__dict__:
        for it in item.tags:
            if it.tag is not None:
                existing.add(it.tag.name)
    dialect = session.get_bind().dialect.name
    for name in seen:
        if name in existing:
            continue
        tag = _get_or_create_tag(session, name)
        if dialect == "sqlite":
            session.execute(
                sqlite_insert(ItemTag)
                .values(item_id=item.id, tag_id=tag.id, source=source, confidence=confidence)
                .on_conflict_do_nothing(index_elements=["item_id", "tag_id"])
            )
        else:
            try:
                with session.begin_nested():
                    session.add(ItemTag(item_id=item.id, tag_id=tag.id, source=source, confidence=confidence))
            except IntegrityError:
                pass
        existing.add(name)
    # Core inserts bypass the ORM collection; expire it so item.tags reloads.
    if "tags" in item.__dict__:
        session.expire(item, ["tags"])
    return seen
