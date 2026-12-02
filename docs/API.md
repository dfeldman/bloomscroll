# BloomScroll HTTP API — v1 (FROZEN CONTRACT)

Base path: `/api/v1`. JSON in/out (`Content-Type: application/json`) unless noted.
This API is the only interface between the Vue client and the Flask server, and is
intended for future non-web clients too. TypeScript mirror: `frontend/src/api/types.ts`.

## Conventions

- **Acting user**: header `X-User-Id: <id>`; or query `?user=<id>` (for plain links such as
  downloads); otherwise the lowest-id user. No authentication. Unknown id → 404 `unknown_user`.
- **Datetimes**: ISO-8601 UTC strings with `Z`, e.g. `"2026-11-30T18:04:00Z"`.
- **Errors**: any non-2xx → `{"error": {"code": "snake_case", "message": "Human text", "details"?: any}}`.
  Common codes: `bad_request` (400), `not_found` (404), `conflict` (409), `fetch_failed` (422),
  `ai_disabled` (409), `ai_error` (502).
- **IDs** are integers. **Image URLs** returned are either `/media/...` (cached locally — preferred)
  or remote `https://...` (fallback while not yet cached), or `null`.
- **Colors**: `#rrggbb` strings. `image_color` = dominant colour of the artwork (for tinting UI).
- **Pagination** (items only): opaque `cursor` string; response `next_cursor` is `null` at the end.
- PATCH bodies are partial: only provided keys change. `null` clears nullable fields.

---

## Users & per-user settings

`User`:
```json
{"id": 1, "name": "Me", "avatar_color": "#e8590c", "created_at": "…Z"}
```

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/users` | – | `User[]` |
| POST | `/users` | `{name, avatar_color?}` | `201 User` (409 `conflict` on duplicate name) |
| PATCH | `/users/{id}` | `{name?, avatar_color?}` | `User` |
| DELETE | `/users/{id}` | – | `204` (400 if it is the last user) |
| GET | `/me` | – | `User` (the acting user) |
| GET | `/me/settings` | – | `UserSettings` (stored values merged over defaults) |
| PATCH | `/me/settings` | partial `UserSettings` (shallow merge; `appearance` is merged one level deep) | `UserSettings` |

`UserSettings` (defaults shown). The server stores this JSON verbatim (merged with defaults);
the client owns the semantics. Unknown keys are preserved.
```json
{
  "appearance": {
    "theme": "auto",            // built-in theme id or a custom theme id; "auto" = follow OS (light/dark pair below)
    "auto_light": "daylight",   // theme used for auto in light mode
    "auto_dark": "midnight",    // theme used for auto in dark mode
    "accent": null,             // "#rrggbb" override of the theme accent, null = theme default
    "ui_font": "inter",         // inter | system | literata | newsreader | fraunces | mono
    "reading_font": "newsreader",
    "font_scale": 1.0,          // 0.85 .. 1.4
    "reading_width": 68,        // ch, 52 .. 90
    "line_height": 1.65,
    "density": "comfortable",   // compact | comfortable | spacious
    "radius": "soft",           // sharp | soft | round
    "reduce_motion": false,
    "tint_with_artwork": true,  // tint headers/player with feed artwork colour
    "custom_themes": []         // CustomTheme[] (see types.ts)
  },
  "reading": {
    "default_view": "cards",    // list | cards | magazine | continuous
    "group_by": "date",         // date | feed | none
    "hide_read": true,
    "sort": "newest",           // newest | oldest
    "mark_read_on_open": true,
    "mark_read_on_scroll": true,// continuous mode: mark items read as they scroll past
    "open_links_in_new_tab": true
  },
  "podcast": {
    "playback_rate": 1.0,
    "skip_back_seconds": 15,
    "skip_forward_seconds": 30,
    "auto_mark_played": true
  }
}
```

---

## Collections (many-to-many with subscriptions)

A collection is a user's named group of subscriptions. A subscription may belong to any
number of collections, or none.

`Collection`:
```json
{"id": 3, "name": "Tech", "color": "#5b7cfa", "icon": "cpu", "description": null,
 "position": 0, "subscription_ids": [4, 9], "unread_count": 12, "created_at": "…Z"}
```

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/collections` | – | `Collection[]` ordered by position |
| POST | `/collections` | `{name, color?, icon?, description?, subscription_ids?}` | `201 Collection` |
| PATCH | `/collections/{id}` | `{name?, color?, icon?, description?, position?, subscription_ids?}` (`subscription_ids` replaces membership) | `Collection` |
| DELETE | `/collections/{id}` | – | `204` (subscriptions are kept) |
| POST | `/collections/reorder` | `{ids: number[]}` | `Collection[]` |
| POST | `/collections/{id}/subscriptions` | `{subscription_ids: number[]}` (add) | `Collection` |
| DELETE | `/collections/{id}/subscriptions/{sub_id}` | – | `Collection` |

---

## Subscriptions (a user's view of a feed)

`Subscription`:
```json
{
  "id": 4, "feed_id": 2,
  "title": "Display title (custom_title ?? feed title ?? url)",
  "custom_title": null, "feed_title": "Ars Technica",
  "url": "https://feeds.arstechnica.com/arstechnica/index", "site_url": "https://arstechnica.com",
  "description": "…", "author": null, "language": "en",
  "kind": "article",                 // article | podcast
  "format": "rss20",
  "image_url": "/media/feeds/ab12.webp", // custom artwork if set, else feed artwork, else favicon
  "image_color": "#d14b2a",
  "favicon_url": "/media/favicons/ab12.png",
  "has_custom_image": false,
  "collection_ids": [3],
  "position": 0,
  "prefs": {},                       // free-form per-subscription client prefs (e.g. {"view":"magazine"})
  "unread_count": 7, "total_count": 120,
  "last_fetched_at": "…Z", "last_success_at": "…Z", "last_error": null, "error_count": 0,
  "next_fetch_at": "…Z",
  "fetch_interval_minutes": null,    // null = system default
  "retention_days": null,            // null = system default, 0 = never expire
  "created_at": "…Z"
}
```

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/discover` | `{url}` (site or feed URL) | `{feeds: [{url, title, kind, format}]}` |
| GET | `/subscriptions` | – | `Subscription[]` |
| POST | `/subscriptions` | `{url, title?, collection_ids?}` | `201 Subscription`. Discovers the feed if `url` is an HTML page, creates/reuses the global Feed, does an initial fetch synchronously (≤ ~20s). 409 `conflict` if already subscribed; 422 `fetch_failed` if no feed found. |
| GET | `/subscriptions/{id}` | – | `Subscription` |
| PATCH | `/subscriptions/{id}` | `{custom_title?, collection_ids?, position?, prefs?, fetch_interval_minutes?, retention_days?}` | `Subscription` (fetch_interval/retention are stored on the shared Feed) |
| DELETE | `/subscriptions/{id}` | – | `204` (Feed deleted when no subscribers remain) |
| POST | `/subscriptions/{id}/refresh` | – | `Subscription` after a forced synchronous fetch |
| POST | `/subscriptions/{id}/image` | multipart `file` (png/jpg/webp/gif ≤ 10MB) | `Subscription` with custom artwork |
| DELETE | `/subscriptions/{id}/image` | – | `Subscription` |
| POST | `/subscriptions/{id}/suggest-collections` | – | `{suggestions: [{collection_id: number|null, name: string, confidence: number}]}` — AI; `collection_id` null = suggests a new collection named `name`. 409 `ai_disabled` if AI is off. |

---

## Items

`ItemSummary` (list shape):
```json
{
  "id": 991, "subscription_id": 4, "feed_id": 2,
  "feed_title": "Ars Technica", "feed_image_url": "/media/feeds/ab12.webp", "feed_image_color": "#d14b2a",
  "kind": "article",                       // feed kind: article | podcast
  "title": "…", "url": "https://…", "author": "…",
  "excerpt": "Plain-text summary, ≤ 320 chars…",
  "image_url": "/media/items/9f/9f3c.webp", "image_color": "#334455",
  "published_at": "…Z", "created_at": "…Z",
  "word_count": 1200, "reading_minutes": 6,
  "read": false, "starred": false,
  "enclosure": {"url": "https://…mp3", "type": "audio/mpeg", "length": 1234567,
                "duration_seconds": 3120, "episode_number": 12, "season_number": 2} ,   // or null
  "playback_position": 0, "playback_completed": false,
  "tags": [{"name": "space", "source": "ai"}],
  "ai_summary": null,                      // string when available
  "content_html": "…"                      // ONLY present when the list was requested with include_content=1
}
```
`Item` (detail) = `ItemSummary` + always `content_html` (sanitized HTML, safe to `v-html`),
`ai_summary_model`, `ai_summary_at`.

| Method | Path | Body/Query | Response |
|---|---|---|---|
| GET | `/items` | query below | `{items: ItemSummary[], next_cursor: string\|null, total?: number}` |
| GET | `/items/{id}` | – | `Item` |
| PATCH | `/items/{id}` | `{read?, starred?, playback_position?, playback_completed?}` | `ItemSummary` |
| POST | `/items/mark-read` | `{item_ids?: number[], subscription_id?, collection_id?, kind?, before?: iso, read?: bool=true}` — with no selector at all, applies to every item of all the user's subscriptions | `{updated: number, item_ids?: number[]}` — `item_ids` lists exactly the items this call changed (omitted when more than 5000), so clients can undo precisely |
| POST | `/items/{id}/summarize` | – | `Item` (generates AI summary synchronously; 409 `ai_disabled`) |
| POST | `/items/{id}/tag` | – | `Item` (re-runs AI tagging; 409 `ai_disabled`) |
| GET | `/counts` | – | `Counts` |

`GET /items` query parameters (all optional):
- `subscription_id`, `collection_id`, `tag` (tag name), `kind` (`article`|`podcast`)
- `state`: `all` (default) | `unread` | `read` | `starred` | `in_progress` (playback started, not completed)
- `q`: case- and accent-insensitive substring search over title, excerpt, author and article text
- `since`: iso — only items published at/after this time (e.g. "today")
- `order`: `newest` (default) | `oldest`
- `limit`: default 40, max 200
- `cursor`: from previous `next_cursor`
- `include_content`: `1` to embed `content_html` in each item (used by **continuous reading mode**)

Only items from feeds the user subscribes to are ever returned.

`Counts`:
```json
{"unread": 120, "starred": 4, "in_progress": 1, "podcasts_unread": 9,
 "subscriptions": {"4": 7, "9": 0}, "collections": {"3": 7}}
```

---

## Tags

`Tag`: `{"name": "space", "count": 14}` — count = items visible to the user carrying the tag.

| Method | Path | Response |
|---|---|---|
| GET | `/tags?limit=100&q=` | `Tag[]` (most used first) |

---

## Import / export

| Method | Path | Body/Query | Response |
|---|---|---|---|
| GET | `/export/opml` | – | `text/x-opml` download (`bloomscroll-subscriptions.opml`). Collections become outline folders; a subscription in N collections appears in each folder; uncategorized at top level. |
| GET | `/export/csv` | – | `text/csv` download, columns: `title,url,site_url,kind,collections` (collections `;`-separated) |
| POST | `/import/opml` | multipart `file` | `{imported: number, skipped: number, collections_created: number, errors: [{url, message}]}`. Feeds are created without blocking; they are fetched in the background. |
| GET | `/export/ebook` | `subscription_id?`, `collection_id?`, `kind?`, `limit?=200`, `mark_read?=0`, `title?`, `tz?` (IANA zone for dates in title/filename; default server local time) | `application/epub+zip` download of the user's **unread** items (chapter per item, grouped by feed, images embedded). |
| GET | `/export/digest` | `collection_ids?` (comma list), `subscription_ids?` (comma list), `since?` (iso, default = local midnight today i.e. last 24h), `title?`, `theme?` (`light`\|`dark`\|`auto`), `tz?` (IANA zone, e.g. `America/Chicago`) | `text/html` download: a **single self-contained static HTML file** (inline CSS/JS, images inlined as data URIs, size-capped) presenting the selected content beautifully, with JS navigation (keyboard ←/→/j/k, section jump menu, search), suitable for sharing anywhere. |

---

## AI (OpenRouter / OpenAI-compatible)

The server calls `{ai_base_url}/chat/completions` with `Authorization: Bearer {ai_api_key}`
and `model: {ai_model}`. Everything AI is optional; when disabled the endpoints return 409 `ai_disabled`.

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/ai/status` | – | `{enabled, base_url, model, configured: bool, pending_tagging: number, pending_summaries: number, last_error: string\|null}` |
| POST | `/ai/test` | `{base_url?, api_key?, model?}` (falls back to saved settings) | `{ok: bool, model: string, message: string, latency_ms: number}` |
| POST | `/ai/tag-backlog` | `{limit?: 50}` | `{queued: number}` — background-tags untagged recent items |
| POST | `/ai/organize` | `{apply?: false}` | `{suggestions: [{subscription_id, collection_ids: number[], new_collections: string[]}], applied: bool}` — proposes (optionally applies) collection membership for all of the user's subscriptions |

---

## System

`SystemSettings` (global; defaults in `backend/app/config.py`):
```json
{"default_fetch_interval_minutes": 60, "retention_days": 30, "min_items_per_feed": 10,
 "expire_unread": true, "max_concurrent_fetches": 4,
 "ai_enabled": false, "ai_base_url": "https://openrouter.ai/api/v1", "ai_api_key": "sk-…abcd",
 "ai_model": "anthropic/claude-haiku-5.5", "ai_auto_tag": true, "ai_auto_summarize": false,
 "ai_max_tags_per_item": 5}
```
`ai_api_key` is always returned **masked** (`""` if unset, else `"••••" + last 4`). Sending a
masked value back (starting with `••••`) leaves the key unchanged.

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/system/status` | – | `{version, scheduler_running, feeds_total, items_total, users_total, last_refresh_at, last_expiry_at, next_refresh_at, media_bytes, db_bytes}` |
| GET | `/system/settings` | – | `SystemSettings` |
| PATCH | `/system/settings` | partial `SystemSettings` | `SystemSettings` (400 on unknown key) |
| POST | `/system/refresh-all` | – | `{queued: number}` — refresh all feeds in background now |
| POST | `/system/expire` | – | `{deleted: number}` — run expiry now |
| GET | `/system/health` | – | `{ok: true}` |

---

## Media

`GET /media/<path>` serves cached artwork/thumbnails (outside `/api/v1`, long cache headers).
