"""AI features for BloomScroll (BE-AI).

Talks to any OpenRouter / OpenAI-compatible ``/chat/completions`` endpoint.
Everything here needs only a SQLAlchemy session plus the system settings
(``app.settings.get_system_settings``) -- never ``current_app`` -- so the background
workers can run from scheduler threads with no Flask context.
"""
from __future__ import annotations

import html as _html
import ipaddress
import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from typing import Any, Iterable
from urllib.parse import urlparse

import requests
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..models import Collection, Feed, Item, ItemTag, Subscription, Tag, User, utcnow
from ..settings import get_system_settings

log = logging.getLogger(__name__)

# --------------------------------------------------------------------------- errors


class AIDisabled(Exception):
    """AI is switched off or not configured (no base URL / API key)."""


class AIError(Exception):
    """The provider call failed or returned something unusable."""


# --------------------------------------------------------------------------- tunables

REQUEST_TIMEOUT = 30  # seconds per HTTP attempt
RETRY_BACKOFF = 2.0  # seconds before the single retry (Retry-After honoured up to MAX_RETRY_WAIT)
MAX_RETRY_WAIT = 10.0
BACKGROUND_DELAY = 0.5  # pause between background provider calls (gentle rate-limit)
TAG_TEXT_CHARS = 1500
SUMMARY_TEXT_CHARS = 6000
VOCAB_SIZE = 60
ORGANIZE_CHUNK = 40
APP_REFERER = "https://github.com/bloomscroll/bloomscroll"
APP_TITLE = "BloomScroll"

# Overridable in tests.
_sleep = time.sleep

# --------------------------------------------------------------------------- prompts

TAG_SYSTEM_PROMPT = """You label articles and podcast episodes for an RSS reader with short topical tags.

Rules:
- Return between 1 and {max_tags} tags; fewer is better than vague ones.
- Tags are lowercase, 1-3 words, hyphenated instead of spaces (e.g. "climate-change", "rust", "space").
- Describe the TOPIC (subject matter), not the format, tone, source or publication ("article", "news", "opinion", "podcast" are NOT tags).
- Strongly prefer reusing a tag from the existing vocabulary when it fits, so tags stay consistent. Only invent a new tag when nothing in the vocabulary fits.
- Give each tag a confidence between 0 and 1.
- Reply with ONLY a JSON object, no prose, no code fences.

Example reply:
{{"tags": [{{"name": "space", "confidence": 0.95}}, {{"name": "nasa", "confidence": 0.8}}]}}"""

TAG_USER_PROMPT = """Existing tag vocabulary (most used first): {vocabulary}

Feed: {feed_title}
Title: {title}

Text:
{text}"""

SUMMARY_SYSTEM_PROMPT = """You write neutral, factual summaries for an RSS reader.

Rules:
- 2 to 4 sentences of plain text, in the same language as the source.
- State the key facts or argument; no opinions, no hype, no speculation beyond the text.
- No preamble ("This article...", "Summary:"), no bullet points, no markdown, no quotes around the answer.
- Reply with the summary only."""

SUMMARY_USER_PROMPT = """{kind_label} from "{feed_title}"
Title: {title}

{text_label}:
{text}"""

SUGGEST_SYSTEM_PROMPT = """You help a user file an RSS/podcast subscription into their collections (folders).
A subscription may belong to several collections.

Rules:
- Suggest up to 3 collections that fit the subscription, best first.
- Prefer the user's EXISTING collections, using their exact names.
- Only propose a NEW collection when no existing one fits well; new names are short (1-3 words), Title Case, broad enough to hold other feeds (e.g. "Science", "Tech News", "Comedy Podcasts").
- Confidence is 0..1. Omit weak matches (below 0.4).
- Reply with ONLY a JSON object, no prose, no code fences.

Example reply:
{"suggestions": [{"name": "Tech", "confidence": 0.9}, {"name": "Open Source", "confidence": 0.6}]}"""

SUGGEST_USER_PROMPT = """Existing collections (name: some member feeds):
{collections}

Subscription to file:
Title: {title}
Kind: {kind}
Site: {site}
Description: {description}
Recent item titles:
{recent}"""

ORGANIZE_SYSTEM_PROMPT = """You organize a user's RSS/podcast subscriptions into collections (folders).
Collections are MANY-TO-MANY: a subscription may go into several collections (usually 1-2), or none if nothing fits.

Rules:
- Reuse the EXISTING collections (exact names) wherever sensible.
- You may introduce a SMALL number of new collections (at most {max_new} new names in this reply) for clear groups of feeds that no existing collection covers. New names are short (1-3 words), Title Case, broad (e.g. "Science", "Design", "News Podcasts"). Never create a collection for a single feed if an existing one fits.
- Use the same name every time you mean the same collection.
- Include every subscription id from the input exactly once.
- Reply with ONLY a JSON object, no prose, no code fences.

Example reply:
{{"assignments": [{{"subscription_id": 4, "collections": ["Tech"]}}, {{"subscription_id": 9, "collections": ["Science", "Space"]}}]}}"""

ORGANIZE_USER_PROMPT = """Existing collections: {collections}

Subscriptions (id | title | kind | description):
{subscriptions}"""

TEST_PROMPT = "Reply with the single word: ok"

COLLECTION_COLORS = ["#5b7cfa", "#e8590c", "#2f9e44", "#ae3ec9", "#1098ad", "#f08c00", "#e64980", "#0ca678", "#7048e8", "#d6336c"]

# --------------------------------------------------------------------------- state (for ai_status)

_lock = threading.Lock()
_state: dict[str, Any] = {"last_error": None, "processed": 0, "errors": 0, "queued": 0}
_inflight: set[int] = set()
_executor: ThreadPoolExecutor | None = None


def _record_error(msg: str | None) -> None:
    with _lock:
        _state["last_error"] = msg
        if msg:
            _state["errors"] += 1


def _get_executor() -> ThreadPoolExecutor:
    global _executor
    with _lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="bloomscroll-ai")
        return _executor


def _submit(fn, *args) -> None:
    """Queue background work. Tests monkeypatch this to run synchronously."""
    _get_executor().submit(fn, *args)


# --------------------------------------------------------------------------- config


def _is_local_url(base_url: str) -> bool:
    try:
        host = (urlparse(base_url).hostname or "").lower()
    except ValueError:
        return False
    if not host:
        return False
    if host in ("localhost", "host.docker.internal") or host.endswith((".localhost", ".local", ".lan", ".internal")):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_loopback or ip.is_private or ip.is_unspecified
    except ValueError:
        return False


def _config(session: Session, overrides: dict | None = None) -> dict[str, Any]:
    s = get_system_settings(session)
    cfg = {
        "enabled": bool(s.get("ai_enabled")),
        "base_url": (s.get("ai_base_url") or "").strip(),
        "api_key": (s.get("ai_api_key") or "").strip(),
        "model": (s.get("ai_model") or "").strip(),
        "auto_tag": bool(s.get("ai_auto_tag")),
        "auto_summarize": bool(s.get("ai_auto_summarize")),
        "max_tags": int(s.get("ai_max_tags_per_item") or 5),
    }
    for k, v in (overrides or {}).items():
        if v is None:
            continue
        if k == "api_key" and isinstance(v, str) and v.startswith("••••"):
            continue  # masked value sent back by the UI -> keep saved key
        cfg[k] = v.strip() if isinstance(v, str) else v
    cfg["max_tags"] = max(1, min(int(cfg["max_tags"]), 12))
    return cfg


def _configured(cfg: dict) -> bool:
    return bool(cfg["base_url"]) and (bool(cfg["api_key"]) or _is_local_url(cfg["base_url"]))


def ai_enabled(session: Session) -> bool:
    cfg = _config(session)
    return cfg["enabled"] and _configured(cfg)


def _require(cfg: dict) -> None:
    if not cfg["enabled"]:
        raise AIDisabled("AI features are disabled. Enable them in Settings → AI.")
    if not cfg["base_url"]:
        raise AIDisabled("AI is not configured: set an API base URL.")
    if not cfg["model"]:
        raise AIDisabled("AI is not configured: set a model.")
    if not cfg["api_key"] and not _is_local_url(cfg["base_url"]):
        raise AIDisabled("AI is not configured: set an API key (only local endpoints may omit it).")


# --------------------------------------------------------------------------- HTTP


def _provider_message(resp: requests.Response) -> str:
    try:
        data = resp.json()
    except ValueError:
        text = (resp.text or "").strip()
        if "<" in text[:200]:  # HTML error page (proxy / wrong base URL): keep only its text
            text = html_to_plain(text)
        return text[:300]
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            msg = err.get("message") or err.get("code") or ""
            meta = err.get("metadata")
            if isinstance(meta, dict) and meta.get("raw"):
                msg = f"{msg} ({str(meta['raw'])[:200]})"
            return str(msg)[:300]
        if isinstance(err, str):
            return err[:300]
        if data.get("message"):
            return str(data["message"])[:300]
    return str(data)[:300]


def _retry_wait(resp: requests.Response | None) -> float:
    if resp is not None:
        ra = resp.headers.get("Retry-After")
        if ra:
            try:
                return max(0.0, min(float(ra), MAX_RETRY_WAIT))
            except ValueError:
                pass
    return RETRY_BACKOFF


def _extract_content(data: Any) -> str:
    if not isinstance(data, dict):
        raise AIError("Provider returned an unexpected response (not a JSON object).")
    if data.get("error"):
        err = data["error"]
        msg = err.get("message") if isinstance(err, dict) else str(err)
        raise AIError(f"Provider error: {msg}")
    try:
        choice = data["choices"][0]
    except (KeyError, IndexError, TypeError):
        raise AIError("Provider response has no choices.")
    msg = choice.get("message") or {}
    content = msg.get("content")
    if content is None and "text" in choice:  # legacy completions shape
        content = choice["text"]
    if isinstance(content, list):  # content parts
        content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    content = (content or "").strip()
    if not content:
        reason = choice.get("finish_reason")
        raise AIError(f"Provider returned an empty reply{f' (finish_reason: {reason})' if reason else ''}.")
    return content


def chat(
    session: Session,
    messages: list[dict],
    *,
    json_mode: bool = False,
    overrides: dict | None = None,
    max_tokens: int = 600,
) -> str:
    """Send a chat completion and return the reply text.

    ``overrides`` (keys: base_url, api_key, model, enabled, ...) take precedence over saved
    settings. Raises AIDisabled when not enabled/configured, AIError on provider failure.
    """
    cfg = _config(session, overrides)
    _require(cfg)
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "HTTP-Referer": APP_REFERER,
        "X-Title": APP_TITLE,
    }
    if cfg["api_key"]:
        headers["Authorization"] = f"Bearer {cfg['api_key']}"
    body: dict[str, Any] = {
        "model": cfg["model"],
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.2,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}

    track = not overrides  # don't let /ai/test experiments pollute last_error
    try:
        content = _post_with_retry(url, headers, body)
    except AIError as e:
        if track:
            _record_error(str(e))
        raise
    if track:
        with _lock:
            _state["last_error"] = None
    return content


def _post_with_retry(url: str, headers: dict, body: dict) -> str:
    retried = False
    dropped_format = False
    while True:
        try:
            resp = requests.post(url, headers=headers, json=body, timeout=REQUEST_TIMEOUT)
        except requests.Timeout:
            if not retried:
                retried = True
                _sleep(RETRY_BACKOFF)
                continue
            raise AIError(f"AI provider timed out after {REQUEST_TIMEOUT}s ({url}).")
        except requests.RequestException as e:
            if not retried:
                retried = True
                _sleep(RETRY_BACKOFF)
                continue
            raise AIError(f"Could not reach AI provider at {url}: {e.__class__.__name__}: {e}")

        status = resp.status_code
        if status == 429 or status >= 500:
            if not retried:
                retried = True
                _sleep(_retry_wait(resp))
                continue
            label = "rate limited" if status == 429 else "server error"
            raise AIError(f"AI provider {label} (HTTP {status}): {_provider_message(resp) or 'no details'}")
        if status == 400 and "response_format" in body and not dropped_format:
            # Some OpenAI-compatible servers reject response_format; we parse JSON from text anyway.
            dropped_format = True
            body = {k: v for k, v in body.items() if k != "response_format"}
            continue
        if status >= 400:
            hint = ""
            if status in (401, 403):
                hint = " Check the API key."
            elif status == 404:
                hint = " Check the base URL and model name."
            raise AIError(f"AI provider error (HTTP {status}): {_provider_message(resp) or 'no details'}.{hint}")
        try:
            data = resp.json()
        except ValueError:
            raise AIError(f"AI provider returned non-JSON response (HTTP {status}): {(resp.text or '')[:200]}")
        return _extract_content(data)


# --------------------------------------------------------------------------- JSON extraction

_FENCE_RE = re.compile(r"```(?:json|JSON)?\s*(.*?)```", re.S)


def extract_json(text: str) -> Any:
    """Robustly pull a JSON object/array out of a model reply (fences, prose, trailing junk)."""
    if text is None:
        raise AIError("Empty reply from AI provider.")
    t = text.strip()
    candidates = [t]
    candidates += [m.strip() for m in _FENCE_RE.findall(t)]
    for c in candidates:
        try:
            return json.loads(c)
        except ValueError:
            pass
    # Scan for the first balanced {...} or [...] that parses.
    dec = json.JSONDecoder()
    for i, ch in enumerate(t):
        if ch in "{[":
            try:
                obj, _ = dec.raw_decode(t[i:])
                return obj
            except ValueError:
                continue
    raise AIError(f"AI reply was not valid JSON: {t[:160]!r}")


def _chat_json(session: Session, messages: list[dict], max_tokens: int = 600) -> Any:
    reply = chat(session, messages, json_mode=True, max_tokens=max_tokens)
    try:
        return extract_json(reply)
    except AIError as e:
        _record_error(str(e))
        raise


# --------------------------------------------------------------------------- text helpers

_SCRIPT_RE = re.compile(r"<(script|style|noscript|template)\b.*?</\1\s*>", re.S | re.I)
_BLOCK_RE = re.compile(r"</?(p|div|br|li|h[1-6]|blockquote|tr|section|article)\b[^>]*>", re.I)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def html_to_plain(html: str | None) -> str:
    if not html:
        return ""
    t = _SCRIPT_RE.sub(" ", html)
    t = _BLOCK_RE.sub(" ", t)
    t = _TAG_RE.sub("", t)
    t = _html.unescape(t)
    return _WS_RE.sub(" ", t).strip()


def _clip(text: str, n: int) -> str:
    if len(text) <= n:
        return text
    cut = text[:n]
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > n * 0.8 else cut) + "…"


def _item_text(item: Item) -> str:
    text = html_to_plain(item.content_html)
    if len(text) < 40 and item.excerpt:
        text = html_to_plain(item.excerpt) if len(item.excerpt) > len(text) else text
    return text


def _is_podcast(item: Item) -> bool:
    if item.feed is not None and item.feed.kind == "podcast":
        return True
    return bool(item.enclosure_type and item.enclosure_type.startswith(("audio/", "video/")))


def _norm_tag(name: Any) -> str | None:
    if not isinstance(name, str):
        return None
    n = name.strip().lower().lstrip("#")
    n = re.sub(r"[\"'`]", "", n)
    n = _WS_RE.sub("-", n)
    n = re.sub(r"[^\w\-+.&]", "", n)
    n = re.sub(r"-{2,}", "-", n).strip("-.")
    if not n or len(n) > 48 or n.isdigit():
        return None
    return n


# --------------------------------------------------------------------------- tagging


def _tag_vocabulary(session: Session, limit: int = VOCAB_SIZE) -> list[str]:
    rows = session.execute(
        select(Tag.name, func.count(ItemTag.item_id).label("n"))
        .join(ItemTag, ItemTag.tag_id == Tag.id)
        .group_by(Tag.id)
        .order_by(func.count(ItemTag.item_id).desc(), Tag.name)
        .limit(limit)
    ).all()
    return [r[0] for r in rows]


def _attach_fallback(session: Session, item: Item, name: str, source: str, confidence: float | None) -> bool:
    norm = _norm_tag(name)
    if not norm:
        return False
    tag = session.execute(select(Tag).where(Tag.name == norm)).scalar_one_or_none()
    if tag is None:
        tag = Tag(name=norm)
        session.add(tag)
        session.flush()
    existing = session.get(ItemTag, (item.id, tag.id))
    if existing is not None:
        return True
    session.add(ItemTag(item_id=item.id, tag_id=tag.id, source=source, confidence=confidence))
    session.flush()
    return True


def _attach(session: Session, item: Item, name: str, confidence: float | None) -> None:
    try:
        from .tags import attach_tags  # BE-FETCH; may not exist yet
    except Exception:  # pragma: no cover - depends on other agent
        attach_tags = None
    if attach_tags is not None:
        try:
            attach_tags(session, item, [name], "ai", confidence)
            return
        except Exception:  # pragma: no cover - defensive
            log.exception("tags.attach_tags failed; using fallback")
    _attach_fallback(session, item, name, "ai", confidence)


def _parse_tags(data: Any, max_tags: int) -> list[tuple[str, float | None]]:
    raw = data.get("tags") if isinstance(data, dict) else data
    if not isinstance(raw, list):
        raise AIError("AI reply did not contain a 'tags' list.")
    out: list[tuple[str, float | None]] = []
    seen: set[str] = set()
    for entry in raw:
        if isinstance(entry, dict):
            name, conf = entry.get("name") or entry.get("tag"), entry.get("confidence")
        else:
            name, conf = entry, None
        norm = _norm_tag(name)
        if not norm or norm in seen:
            continue
        try:
            conf = None if conf is None else max(0.0, min(1.0, float(conf)))
        except (TypeError, ValueError):
            conf = None
        seen.add(norm)
        out.append((norm, conf))
    out.sort(key=lambda t: -(t[1] if t[1] is not None else 0.5))
    strong = [t for t in out if t[1] is None or t[1] >= 0.35]
    return (strong or out[:1])[:max_tags]


def tag_item(session: Session, item: Item) -> list[str]:
    """Generate AI tags for one item; stores them with source='ai' and sets ai_tags_status."""
    cfg = _config(session)
    _require(cfg)
    text = _item_text(item)
    feed_title = (item.feed.title if item.feed else None) or "Unknown feed"
    vocab = _tag_vocabulary(session)
    messages = [
        {"role": "system", "content": TAG_SYSTEM_PROMPT.format(max_tags=cfg["max_tags"])},
        {
            "role": "user",
            "content": TAG_USER_PROMPT.format(
                vocabulary=", ".join(vocab) if vocab else "(none yet)",
                feed_title=feed_title,
                title=item.title or "(untitled)",
                text=_clip(text, TAG_TEXT_CHARS) or "(no text)",
            ),
        },
    ]
    try:
        data = _chat_json(session, messages, max_tokens=300)
        tags = _parse_tags(data, cfg["max_tags"])
        if not tags:
            raise AIError("AI returned no usable tags.")
    except AIError:
        item.ai_tags_status = "error"
        session.flush()
        raise

    # Replace previous AI tags (feed tags are kept).
    for it in list(item.tags):
        if it.source == "ai":
            item.tags.remove(it)
    session.flush()
    for name, conf in tags:
        _attach(session, item, name, conf)
    item.ai_tags_status = "done"
    session.flush()
    session.expire(item, ["tags"])  # make item.tags reflect rows added by attach helpers
    return [n for n, _ in tags]


# --------------------------------------------------------------------------- summaries

_PREAMBLE_RE = re.compile(r"^(summary|tl;?dr|here(?:'s| is) (?:a |the )?(?:\w+ )?summary)\s*[:\-–—]\s*", re.I)


def _clean_summary(text: str) -> str:
    t = text.strip()
    t = re.sub(r"^```\w*\s*|\s*```$", "", t)
    t = _PREAMBLE_RE.sub("", t)
    t = t.replace("**", "")
    t = _WS_RE.sub(" ", t).strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'“”":
        t = t[1:-1].strip()
    return _clip(t, 1200)


def summarize_item(session: Session, item: Item) -> str:
    """Generate a 2–4 sentence neutral summary; writes item.ai_summary* fields."""
    cfg = _config(session)
    _require(cfg)
    text = _item_text(item)
    if len(text) < 80:
        item.ai_summary_status = "skipped"
        session.flush()
        return item.ai_summary or ""
    podcast = _is_podcast(item)
    messages = [
        {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": SUMMARY_USER_PROMPT.format(
                kind_label="Podcast episode" if podcast else "Article",
                feed_title=(item.feed.title if item.feed else None) or "Unknown feed",
                title=item.title or "(untitled)",
                text_label="Show notes" if podcast else "Text",
                text=_clip(text, SUMMARY_TEXT_CHARS),
            ),
        },
    ]
    try:
        reply = chat(session, messages, max_tokens=350)
        summary = _clean_summary(reply)
        if not summary:
            raise AIError("AI returned an empty summary.")
    except AIError:
        item.ai_summary_status = "error"
        session.flush()
        raise
    item.ai_summary = summary
    item.ai_summary_model = cfg["model"]
    item.ai_summary_status = "done"
    item.ai_summary_at = utcnow()
    session.flush()
    return summary


# --------------------------------------------------------------------------- collections


def _sub_title(sub: Subscription) -> str:
    return sub.custom_title or (sub.feed.title if sub.feed else None) or (sub.feed.url if sub.feed else "") or f"#{sub.id}"


def _clean_collection_name(name: Any) -> str | None:
    if not isinstance(name, str):
        return None
    n = _WS_RE.sub(" ", name).strip().strip("\"'`#*").strip()
    if not n or len(n) > 60:
        return None
    return n


def _confidence(v: Any, default: float = 0.5) -> float:
    try:
        return round(max(0.0, min(1.0, float(v))), 3)
    except (TypeError, ValueError):
        return default


def _user_collections(session: Session, user: User) -> list[Collection]:
    return list(
        session.execute(select(Collection).where(Collection.user_id == user.id).order_by(Collection.position, Collection.id))
        .scalars()
        .all()
    )


def suggest_collections(session: Session, user: User, sub: Subscription) -> list[dict]:
    """Up to 3 ``{collection_id|None, name, confidence}``; None id = proposed new collection."""
    cfg = _config(session)
    _require(cfg)
    cols = _user_collections(session, user)
    col_lines = []
    for c in cols:
        members = [_sub_title(s) for s in c.subscriptions if s.id != sub.id][:4]
        col_lines.append(f"- {c.name}: {', '.join(members) if members else '(empty)'}")
    recent = session.execute(
        select(Item.title).where(Item.feed_id == sub.feed_id).order_by(Item.published_at.desc()).limit(8)
    ).scalars().all()
    feed = sub.feed
    messages = [
        {"role": "system", "content": SUGGEST_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": SUGGEST_USER_PROMPT.format(
                collections="\n".join(col_lines) if col_lines else "(none yet)",
                title=_sub_title(sub),
                kind=feed.kind if feed else "article",
                site=(feed.site_url if feed else None) or "-",
                description=_clip(html_to_plain(feed.description if feed else ""), 400) or "-",
                recent="\n".join(f"- {t}" for t in recent if t) or "-",
            ),
        },
    ]
    data = _chat_json(session, messages, max_tokens=300)
    raw = data.get("suggestions") if isinstance(data, dict) else data
    if not isinstance(raw, list):
        raise AIError("AI reply did not contain a 'suggestions' list.")
    by_name = {c.name.casefold(): c for c in cols}
    current = {c.id for c in sub.collections}
    out: list[dict] = []
    seen: set[str] = set()
    for entry in raw:
        name = _clean_collection_name(entry.get("name") if isinstance(entry, dict) else entry)
        if not name or name.casefold() in seen:
            continue
        seen.add(name.casefold())
        conf = _confidence(entry.get("confidence") if isinstance(entry, dict) else None)
        col = by_name.get(name.casefold())
        if col is not None and col.id in current:
            continue  # already a member
        out.append({"collection_id": col.id if col else None, "name": col.name if col else name, "confidence": conf})
    out.sort(key=lambda d: -d["confidence"])
    return out[:3]


def _chunks(seq: list, n: int) -> Iterable[list]:
    for i in range(0, len(seq), n):
        yield seq[i : i + n]


def organize(session: Session, user: User, apply: bool = False) -> list[dict]:
    """Propose (and optionally apply) collection membership for all the user's subscriptions.

    Returns ``[{subscription_id, collection_ids, new_collections}]``. With ``apply=True`` new
    collections are created (case-insensitively deduplicated), memberships are ADDED (never
    removed) and the session is committed; the returned ``collection_ids`` then include the
    ids of the newly created collections.
    """
    cfg = _config(session)
    _require(cfg)
    subs = list(
        session.execute(select(Subscription).where(Subscription.user_id == user.id).order_by(Subscription.position, Subscription.id))
        .scalars()
        .all()
    )
    if not subs:
        return []
    cols = _user_collections(session, user)
    by_name: dict[str, Collection] = {c.name.casefold(): c for c in cols}
    new_names: dict[str, str] = {}  # casefold -> display name (proposed across chunks)
    sub_ids = {s.id for s in subs}
    assigned: dict[int, list[str]] = {}

    for chunk in _chunks(subs, ORGANIZE_CHUNK):
        known = [c.name for c in cols] + list(new_names.values())
        lines = []
        for s in chunk:
            desc = _clip(html_to_plain(s.feed.description if s.feed else ""), 140) or "-"
            lines.append(f"{s.id} | {_sub_title(s)} | {s.feed.kind if s.feed else 'article'} | {desc}")
        max_new = max(2, min(6, len(chunk) // 6 + 1))
        messages = [
            {"role": "system", "content": ORGANIZE_SYSTEM_PROMPT.format(max_new=max_new)},
            {
                "role": "user",
                "content": ORGANIZE_USER_PROMPT.format(
                    collections=", ".join(known) if known else "(none yet)",
                    subscriptions="\n".join(lines),
                ),
            },
        ]
        data = _chat_json(session, messages, max_tokens=min(4000, 120 + 40 * len(chunk)))
        raw = data.get("assignments") if isinstance(data, dict) else data
        if not isinstance(raw, list):
            raise AIError("AI reply did not contain an 'assignments' list.")
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            try:
                sid = int(entry.get("subscription_id"))
            except (TypeError, ValueError):
                continue
            if sid not in sub_ids:
                continue
            names = entry.get("collections") or entry.get("collection_names") or []
            if isinstance(names, str):
                names = [names]
            for n in names:
                name = _clean_collection_name(n)
                if not name:
                    continue
                key = name.casefold()
                if key not in by_name and key not in new_names:
                    new_names[key] = name
                lst = assigned.setdefault(sid, [])
                if key not in lst:
                    lst.append(key)

    created: dict[str, Collection] = {}
    if apply:
        used = {k for keys in assigned.values() for k in keys if k not in by_name}
        pos = max([c.position or 0 for c in cols], default=-1)
        for i, key in enumerate(sorted(used)):
            pos += 1
            col = Collection(
                user_id=user.id,
                name=new_names[key],
                color=COLLECTION_COLORS[(len(cols) + i) % len(COLLECTION_COLORS)],
                position=pos,
            )
            session.add(col)
            created[key] = col
        session.flush()

    results: list[dict] = []
    for s in subs:
        keys = assigned.get(s.id, [])
        col_ids: list[int] = []
        new_cols: list[str] = []
        for key in keys:
            col = by_name.get(key) or created.get(key)
            if key not in by_name:
                new_cols.append(new_names[key])
            if col is not None:
                col_ids.append(col.id)
                if apply and col not in s.collections:
                    s.collections.append(col)
        results.append({"subscription_id": s.id, "collection_ids": col_ids, "new_collections": new_cols})

    if apply:
        session.commit()
    return results


# --------------------------------------------------------------------------- background


AUTO_MAX_AGE_DAYS = 7  # background tagging/summaries only for items published in the last week


def on_new_items(item_ids: list[int]) -> None:
    """Called by the fetcher after new items are committed. Never raises."""
    try:
        ids = [int(i) for i in (item_ids or [])]
        if not ids:
            return
        from ..db import session_scope

        with session_scope() as s:
            cfg = _config(s)
            if not (cfg["enabled"] and _configured(cfg)):
                return
            do_tag, do_sum = cfg["auto_tag"], cfg["auto_summarize"]
            if not (do_tag or do_sum):
                return
            # Only auto-process recent items: importing a big back catalogue (e.g. a podcast with
            # retention_days=0) must not queue hundreds of paid AI calls. Older items can still be
            # processed on demand or via /ai/tag-backlog.
            from datetime import timedelta

            recent_cutoff = utcnow() - timedelta(days=AUTO_MAX_AGE_DAYS)
            items = (
                s.execute(select(Item).where(Item.id.in_(ids), Item.published_at >= recent_cutoff))
                .scalars()
                .all()
            )
            queue = []
            for it in items:
                want = False
                if do_tag and it.ai_tags_status is None:
                    it.ai_tags_status = "pending"
                    want = True
                if do_sum and it.ai_summary is None and it.ai_summary_status is None:
                    it.ai_summary_status = "pending"
                    want = True
                if want:
                    queue.append(it.id)
        if queue:
            _enqueue(queue)
    except Exception:  # never propagate into the fetcher
        log.exception("ai.on_new_items failed")


def queue_tag_backlog(limit: int = 50) -> int:
    """Queue background tagging of untagged items from the last 7 days (newest first)."""
    from ..db import session_scope

    limit = max(1, min(int(limit or 50), 1000))
    with session_scope() as s:
        cfg = _config(s)
        _require(cfg)
        with _lock:
            busy = set(_inflight)
        since = utcnow() - timedelta(days=7)
        q = (
            select(Item)
            .where(Item.created_at >= since)  # first seen in the last 7 days
            .where(or_(Item.ai_tags_status.is_(None), Item.ai_tags_status == "pending"))
            .order_by(Item.published_at.desc())
        )
        if busy:
            q = q.where(Item.id.not_in(busy))
        items = s.execute(q.limit(limit)).scalars().all()
        ids = []
        for it in items:
            it.ai_tags_status = "pending"
            ids.append(it.id)
    if ids:
        _enqueue(ids)
    return len(ids)


def resume_pending(limit: int = 500) -> int:
    """Called once at startup. Items marked 'pending' by a previous process were only queued in
    memory, so they would stay 'pending' forever. Re-queue them (newest first) when AI is on;
    otherwise clear the marker. Never raises; returns the number re-queued."""
    from ..db import session_scope

    try:
        pending = or_(Item.ai_tags_status == "pending", Item.ai_summary_status == "pending")
        with session_scope() as s:
            cfg = _config(s)
            if not (cfg["enabled"] and _configured(cfg)):
                _release(s, list(s.execute(select(Item.id).where(pending)).scalars()))
                return 0
            ids = list(
                s.execute(select(Item.id).where(pending).order_by(Item.published_at.desc()).limit(limit)).scalars()
            )
            overflow = list(s.execute(select(Item.id).where(pending).where(Item.id.not_in(ids))).scalars()) if ids else []
            if overflow:
                _release(s, overflow)
        if ids:
            _enqueue(ids)
        return len(ids)
    except Exception:  # noqa: BLE001
        log.exception("ai.resume_pending failed")
        return 0


def _enqueue(ids: list[int]) -> None:
    with _lock:
        _inflight.update(ids)
        _state["queued"] += len(ids)
    _submit(_process_items, list(ids))


def _process_items(ids: list[int]) -> None:
    from ..db import session_scope

    try:
        for n, item_id in enumerate(ids):
            if n:
                _sleep(BACKGROUND_DELAY)
            try:
                with session_scope() as s:
                    item = s.get(Item, item_id)
                    if item is None:
                        continue
                    try:
                        for field, fn in (("ai_tags_status", tag_item), ("ai_summary_status", summarize_item)):
                            if getattr(item, field) != "pending":
                                continue
                            try:
                                fn(s, item)
                            except AIError as e:  # tag/summary failures are independent
                                log.warning("AI %s for item %s failed: %s", fn.__name__, item_id, e)
                                if getattr(item, field) == "pending":
                                    setattr(item, field, "error")
                            # Commit after each step: the next step makes a slow provider call,
                            # and an open write transaction would hold SQLite's write lock
                            # (blocking every other writer) for the whole call.
                            s.commit()
                        with _lock:
                            _state["processed"] += 1
                    except AIDisabled:
                        # AI switched off mid-queue: release everything still pending.
                        _release(s, ids[n:])
                        return
            except Exception as e:  # pragma: no cover - defensive
                log.exception("AI worker error for item %s", item_id)
                _record_error(f"Background worker error: {e}")
            finally:
                with _lock:
                    _inflight.discard(item_id)
    finally:
        with _lock:
            _inflight.difference_update(ids)


def _release(session: Session, ids: list[int]) -> None:
    for it in session.execute(select(Item).where(Item.id.in_(ids))).scalars():
        if it.ai_tags_status == "pending":
            it.ai_tags_status = None
        if it.ai_summary_status == "pending":
            it.ai_summary_status = None


def ai_status(session: Session) -> dict:
    cfg = _config(session)
    pending_tags = session.execute(select(func.count(Item.id)).where(Item.ai_tags_status == "pending")).scalar() or 0
    pending_sum = session.execute(select(func.count(Item.id)).where(Item.ai_summary_status == "pending")).scalar() or 0
    with _lock:
        last_error = _state["last_error"]
    return {
        "enabled": cfg["enabled"],
        "base_url": cfg["base_url"],
        "model": cfg["model"],
        "configured": _configured(cfg),
        "pending_tagging": int(pending_tags),
        "pending_summaries": int(pending_sum),
        "last_error": last_error,
    }


def run_connection_test(session: Session, overrides: dict | None = None) -> dict:
    """Used by POST /ai/test: never raises; returns {ok, model, message, latency_ms}."""
    ov = {k: v for k, v in (overrides or {}).items() if k in ("base_url", "api_key", "model") and v not in (None, "")}
    ov["enabled"] = True  # allow testing before switching AI on
    cfg = _config(session, ov)
    start = time.monotonic()
    try:
        reply = chat(session, [{"role": "user", "content": TEST_PROMPT}], overrides=ov, max_tokens=10)
        ok, message = True, f"Connected. Model replied: {_clip(reply, 80)}"
    except AIDisabled as e:
        ok, message = False, str(e)
    except AIError as e:
        ok, message = False, str(e)
    latency = int((time.monotonic() - start) * 1000)
    return {"ok": ok, "model": cfg["model"], "message": message, "latency_ms": latency}
