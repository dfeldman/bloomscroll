# 🌸 BloomScroll

A beautiful, self-hosted RSS / Atom / podcast reader for your home network.

- **Feeds**: RSS 0.9x/1.0/2.0, Atom 0.3/1.0, iTunes/podcast namespaces, media RSS. Auto-discovery from any website URL.
- **Collections**: group feeds into collections (many-to-many — a feed can live in several).
- **Reading**: list, cards, magazine and **continuous** (Google Reader-style) views; split-pane reader on desktop; read/unread, stars, search, tags, keyboard shortcuts.
- **Podcasts**: persistent player that keeps playing as you navigate, full-screen player, Up Next queue, speed control, sleep timer, resume position synced to the server, lock-screen controls (Media Session).
- **Themes**: 10+ built-in themes, auto light/dark, custom theme editor, accent colour, UI and reading fonts, size, width, density, corner radius.
- **Artwork**: feed and item images cached locally (WebP) with dominant colours that tint the UI; upload custom artwork per feed.
- **Automatic updates**: in-process scheduler refreshes feeds on per-feed intervals with conditional GET and error backoff.
- **Expiry**: old items are removed according to a retention policy (starred and in-progress items are kept).
- **Export**: OPML and CSV of subscriptions; **EPUB ebook of unread items**; a **self-contained static HTML “Today” digest** of any set of feeds/collections to share anywhere.
- **AI (optional)**: tagging, summaries and collection suggestions through any OpenRouter / OpenAI-compatible endpoint (OpenRouter, OpenAI, Ollama, LM Studio…).
- **Multi-user** without authentication (pick a user from the switcher) — designed for a trusted home network.
- **Clean JSON API** (`/api/v1`, documented in [docs/API.md](docs/API.md)) so other clients can be built.

## Quick start (Docker)

```bash
docker compose up -d --build
```

Or with Podman:

```bash
podman build --format docker -t bloomscroll .
```

```bash
podman run -d --name bloomscroll -p 8000:8000 -v bloomscroll-data:/data --restart unless-stopped bloomscroll
```

(`--format docker` keeps the image's HEALTHCHECK, which the OCI format drops.)

Open http://localhost:8000 (or `http://<your-server>:8000` from other devices). Data (SQLite DB and cached media) lives in the `bloomscroll-data` volume.

## Development

Requirements: Python 3.13 (via [uv](https://github.com/astral-sh/uv)), Node 20+.

```bash
./scripts/dev.sh
```

That starts Flask on :8000 and Vite on :5173 (open http://localhost:5173). Or run them separately:

```bash
cd backend && .venv/bin/python run.py
```

```bash
cd frontend && npm run dev
```

Seed some sample feeds:

```bash
cd backend && .venv/bin/python seed.py
```

Run the backend tests:

```bash
cd backend && .venv/bin/python -m pytest -q
```

## Configuration

Environment variables (all optional):

| Variable | Default | Meaning |
|---|---|---|
| `BLOOMSCROLL_DATA_DIR` | `backend/data` | Where the SQLite DB and media cache live |
| `BLOOMSCROLL_SCHEDULER` | `1` | Set `0` to disable background refresh |
| `BLOOMSCROLL_AI_BASE_URL` | `https://openrouter.ai/api/v1` | Default AI endpoint |
| `BLOOMSCROLL_AI_API_KEY` | – | Default AI key |
| `BLOOMSCROLL_AI_MODEL` | `anthropic/claude-haiku-5.5` | Default AI model |
| `PORT` | `8000` | HTTP port |

Everything else (refresh interval, retention, AI settings, themes) is configured in the app under **Settings**.

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Flask + SQLAlchemy 2 + SQLite (WAL) backend with APScheduler; Vue 3 + TypeScript + Pinia + vue-router frontend with a token-based theme system.
