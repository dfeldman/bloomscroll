# BloomScroll — architecture, ownership and internal contracts

BloomScroll is a self-hosted RSS/Atom/podcast reader. Flask + SQLAlchemy 2 + SQLite backend,
Vue 3 + TypeScript + Pinia + vue-router frontend. Multi-user without auth (`X-User-Id`).

- Backend runs on **port 8000** (`cd backend && .venv/bin/python run.py`). Never use 5000 (macOS AirPlay).
- Frontend dev server: Vite on **5173**, proxies `/api` and `/media` to 8000.
- Production: `npm run build` → Flask serves `frontend/dist`.
- Python: `backend/.venv` (Python 3.13). Installed: flask, sqlalchemy, feedparser, requests, nh3,
  pillow, apscheduler (3.x), ebooklib, lxml, beautifulsoup4, python-dateutil, pytest.
  Install more with `uv pip install --python backend/.venv/bin/python <pkg>` only if truly needed.
- Node: frontend deps installed: vue 3.5, pinia, vue-router, lucide-vue-next (icons),
  @vueuse/core, fonts @fontsource-variable/{inter,newsreader,literata,fraunces,jetbrains-mono}.

## Frozen files (owned by the integrator — DO NOT EDIT; ask in your final report if a change is needed)

- `docs/API.md`, `docs/ARCHITECTURE.md`
- `backend/app/__init__.py`, `backend/app/models.py`, `backend/app/db.py`, `backend/app/config.py`,
  `backend/app/settings.py`, `backend/app/api/__init__.py`, `backend/tests/conftest.py`
- `frontend/src/api/types.ts`, `frontend/src/api/client.ts`, `frontend/src/router.ts`, `frontend/src/main.ts`,
  `frontend/src/stores/library.ts`, `frontend/src/stores/session.ts`, `frontend/src/stores/ui.ts`,
  `frontend/src/styles/tokens.css`, `frontend/vite.config.ts`, `frontend/index.html`

## Ownership (each agent edits ONLY its own files; create new files freely inside your own folders)

| Agent | Owns |
|---|---|
| **BE-API** | `backend/app/api/{users,collections,subscriptions,items,tags,system}.py`, `backend/app/serializers.py`, `backend/app/queries.py`, `backend/tests/test_api_*.py`, `backend/run.py`, `backend/seed.py` |
| **BE-FETCH** | `backend/app/services/{fetcher,discovery,sanitize,images,scheduler,expiry,tags}.py`, `backend/tests/test_fetch*.py`, `backend/tests/test_expiry.py`, `backend/tests/fixtures/` |
| **BE-EXPORT** | `backend/app/api/exports.py`, `backend/app/services/{opml,csv_export,ebook,digest}.py`, `backend/app/templates/digest*`, `backend/tests/test_export*.py` |
| **BE-AI** | `backend/app/api/ai.py`, `backend/app/services/ai.py`, `backend/tests/test_ai*.py` |
| **FE-SHELL** | `frontend/src/App.vue`, `frontend/src/components/layout/**`, `frontend/src/components/ui/**` (keep existing component props stable), `frontend/src/styles/base.css`, `frontend/src/composables/useBreakpoints.ts`, `frontend/src/views/NotFoundView.vue` |
| **FE-THEME** | `frontend/src/theme/**`, `frontend/src/views/SettingsView.vue`, `frontend/src/components/settings/**` |
| **FE-READ** | `frontend/src/views/{TimelineView,ReaderView}.vue`, `frontend/src/components/items/**`, `frontend/src/stores/items.ts`, `frontend/src/composables/{useKeyboard,useInfiniteScroll}.ts` |
| **FE-POD** | `frontend/src/stores/player.ts` (keep its exported API), `frontend/src/components/player/**`, `frontend/src/views/{PodcastsView,PodcastShowView}.vue` |
| **FE-MANAGE** | `frontend/src/views/ManageView.vue`, `frontend/src/components/feeds/**`, `frontend/src/components/export/**` |

## Backend internal service contracts (implement exactly these signatures)

All services take an explicit SQLAlchemy `Session` (request code passes `app.db.db_session`;
background code uses `with app.db.session_scope() as s:`). Services must not commit when given the
request session unless stated; the API layer commits. Background jobs commit via `session_scope`.

### BE-FETCH: `app/services/sanitize.py`
```python
def sanitize_html(html: str | None, base_url: str | None = None) -> str: ...   # nh3; absolutize src/href; strip scripts/styles/tracking pixels; lazy-load imgs; links rel=noopener target=_blank
def html_to_text(html: str | None) -> str: ...
def make_excerpt(html: str | None, max_len: int = 320) -> str: ...
```
### BE-FETCH: `app/services/images.py`
```python
@dataclass
class CachedImage: path: str; color: str | None          # path relative to MEDIA_DIR
def cache_remote_image(url: str, kind: str, max_size: int = 800) -> CachedImage | None: ...  # kind: 'feeds'|'items'|'favicons'; webp output; never raises
def save_uploaded_image(file_storage) -> CachedImage: ...  # raises ValueError on invalid image; stored under 'custom/'
def delete_media(rel_path: str | None) -> None: ...
```
### BE-FETCH: `app/services/discovery.py`
```python
def discover_feeds(url: str) -> list[dict]: ...  # [{url, title, kind, format}] ; url may be a feed or an HTML page (link rel=alternate, common paths)
```
### BE-FETCH: `app/services/fetcher.py`
```python
class FetchError(Exception): ...
@dataclass
class RefreshResult: new_items: int; error: str | None
def ensure_feed(session, url: str, *, fetch: bool = True, title: str | None = None) -> Feed: ...
    # normalize url; reuse existing Feed by url; if url is HTML, discover first feed; when fetch=True do initial
    # refresh and raise FetchError if nothing parseable. With fetch=False just create row with next_fetch_at=now.
def refresh_feed(session, feed: Feed, *, force: bool = False) -> RefreshResult: ...
    # requests (UA, timeout, ETag/Last-Modified unless force) -> feedparser.parse(bytes). RSS 0.9x/1.0/2.0, Atom 0.3/1.0,
    # iTunes/podcast namespaces, media:* . Upserts items by (feed_id, guid); skips ExpiredGuid tombstones and entries older than
    # the retention cutoff; sets kind='podcast' if most entries have audio enclosures or itunes tags; caches feed + item images;
    # attaches feed <category> tags via tags.attach_tags(..., source='feed'); updates bookkeeping & next_fetch_at
    # (backoff on errors). Calls app.services.ai.on_new_items(new_item_ids) after commit (import lazily; ignore ImportError).
def refresh_feeds_async(feed_ids: list[int] | None = None) -> int: ...  # background thread pool; None = all feeds; returns count queued
```
### BE-FETCH: `app/services/tags.py`
```python
def normalize_tag(name: str) -> str | None: ...     # lowercase, trim, collapse whitespace to '-', max 48 chars, drop junk
def attach_tags(session, item: Item, names: list[str], source: str, confidence: float | None = None) -> list[str]: ...
```
### BE-FETCH: `app/services/scheduler.py` / `expiry.py`
```python
def start_scheduler(app) -> None: ...      # APScheduler BackgroundScheduler: every minute refresh due feeds (next_fetch_at <= now), hourly expiry
def scheduler_status() -> dict: ...        # {running, last_refresh_at, last_expiry_at, next_refresh_at} (datetimes or None)
def expire_items(session) -> int: ...      # policy: delete items older than retention (feed.retention_days ?? system retention_days; 0 = never),
                                           # except: starred by anyone, playback in progress, the newest min_items_per_feed per feed,
                                           # and unread items when expire_unread is False. Writes ExpiredGuid tombstones.
```
### BE-AI: `app/services/ai.py`
```python
class AIDisabled(Exception): ...
class AIError(Exception): ...
def ai_enabled(session) -> bool: ...
def chat(session, messages: list[dict], *, json_mode: bool = False, overrides: dict | None = None, max_tokens: int = 600) -> str: ...
def tag_item(session, item: Item) -> list[str]: ...            # writes tags with source='ai', sets item.ai_tags_status
def summarize_item(session, item: Item) -> str: ...            # writes item.ai_summary* fields
def suggest_collections(session, user: User, sub: Subscription) -> list[dict]: ...
def organize(session, user: User, apply: bool = False) -> list[dict]: ...
def on_new_items(item_ids: list[int]) -> None: ...             # background; no-op unless ai_enabled & auto flags
def queue_tag_backlog(limit: int = 50) -> int: ...
def ai_status(session) -> dict: ...
```
### BE-EXPORT
```python
# opml.py
def export_opml(session, user) -> str
def import_opml(session, user, data: bytes) -> dict           # uses fetcher.ensure_feed(fetch=False) then fetcher.refresh_feeds_async(ids)
# csv_export.py
def export_csv(session, user) -> str
# ebook.py
def build_epub(session, user, *, subscription_id=None, collection_id=None, kind=None, limit=200, title=None) -> tuple[bytes, list[int]]  # (epub bytes, item ids)
# digest.py
def build_digest_html(session, user, *, collection_ids=None, subscription_ids=None, since=None, title=None, theme="auto") -> str
```
BE-API exposes reusable query helpers in `app/queries.py` (e.g. `visible_items_query(session, user)`),
but other agents run concurrently, so BE-EXPORT and BE-AI should write their own small queries
rather than depending on `queries.py`.

## Frontend contracts

- API access ONLY through `@/api/client` (`api.items.list(...)` etc.) — never raw fetch.
- Global state: `useLibraryStore()` (collections, subscriptions, counts), `useSessionStore()` (users,
  current user, settings), `useUiStore()` (toasts, dialogs, sidebar), `usePlayerStore()` (podcast audio).
- Icons: `lucide-vue-next` only. No other UI libraries. No Tailwind. Plain scoped CSS using tokens.
- **Every colour, font, radius, shadow and spacing must come from the CSS variables in
  `src/styles/tokens.css`** so themes work everywhere. Never hard-code colours (exception: artwork-derived
  colours from the API, applied via inline style custom properties).
- Mobile first: must work at 360px wide; desktop layout ≥ 1024px. Touch targets ≥ 40px.
- Shared components already available (FE-SHELL may restyle them but must keep props/emits):
  - `components/ui/BaseModal.vue` — props `open: boolean`, `title?: string`, `size?: 'sm'|'md'|'lg'`; emits `close`; slots default, `footer`. Centered dialog on desktop, bottom sheet on mobile.
  - `components/ui/FeedArt.vue` — props `src?: string|null`, `title: string`, `color?: string|null`, `size?: number` (px), `rounded?: 'sm'|'md'|'lg'|'full'`. Artwork with tasteful monogram fallback.
  - `components/ui/EmptyState.vue` — props `icon?: Component`, `title: string`, `message?: string`; default slot for actions.
  - `components/ui/Spinner.vue` — prop `size?: number`.
  - Toasts: `useUiStore().toast('Saved', 'success'|'error'|'info')`.
  - Dialog triggers in ui store: `ui.openAddFeed(url?)`, `ui.addFeedOpen`; `ui.playerExpanded`; `ui.sidebarOpen`.
- Global CSS utility classes from `styles/base.css`: `.btn`, `.btn-primary`, `.btn-ghost`, `.btn-danger`,
  `.btn-sm`, `.icon-btn`, `.input`, `.select`, `.card`, `.chip`, `.chip-active`, `.muted`, `.eyebrow`,
  `.scroll-y`, `.sr-only`, `.stack` (vertical flex gap), `.row` (horizontal flex gap, centered).

## Design direction (applies to every UI agent)

BloomScroll should feel like a premium editorial reading app — calm, warm, artwork-forward.
- Typography-led: UI in the UI font (default Inter Variable), headlines and article bodies in the
  reading font (default Newsreader). Generous line-height; tabular numerals for counts.
- Soft surfaces layered on a tinted background; hairline borders (`--border`); restrained shadows;
  frosted translucent sticky headers (`backdrop-filter: blur`).
- Artwork matters: feed/podcast art and item hero images are prominent; use `image_color` to tint
  (e.g. a subtle gradient wash behind a feed header or the full-screen player).
- Motion: short (150–250ms), eased (`--ease`), respects `prefers-reduced-motion` and the
  `reduce_motion` setting (`:root[data-reduce-motion]`).
- Empty, loading (skeleton shimmer) and error states are designed, never blank.
- The accent colour is used sparingly: unread dots, primary buttons, active nav, progress.
