"""BloomScroll Flask app factory. FROZEN CONTRACT (owned by the integrator).

Every API module in app/api/ exposes `bp: flask.Blueprint` with NO url_prefix;
they are all mounted under /api/v1 here.
"""
from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, abort, send_from_directory

from .config import Config
from .db import db_session, init_engine

API_MODULES = ["users", "collections", "subscriptions", "items", "tags", "system", "exports", "ai"]


def create_app(config_object: type[Config] | None = None) -> Flask:
    cfg = config_object or Config
    app = Flask(__name__, static_folder=None)
    app.config.from_object(cfg)
    Path(app.config["DATA_DIR"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["MEDIA_DIR"]).mkdir(parents=True, exist_ok=True)

    init_engine(app.config["DATABASE_URL"])

    from .api import register_api

    register_api(app, API_MODULES)

    @app.teardown_appcontext
    def _remove_session(exc=None):
        db_session.remove()

    @app.get("/media/<path:filename>")
    def media(filename: str):
        resp = send_from_directory(app.config["MEDIA_DIR"], filename, max_age=60 * 60 * 24 * 30)
        return resp

    # Serve the built Vue SPA (production). In dev, Vite serves the frontend and proxies /api + /media.
    dist = Path(app.config["FRONTEND_DIST"])

    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def spa(path: str):
        if path.startswith(("api/", "media/")):
            abort(404)
        if not dist.exists():
            return ("BloomScroll API is running. Frontend not built: run `npm run build` in frontend/, "
                    "or use the Vite dev server on :5173."), 200
        target = dist / path
        if path and target.is_file():
            resp = send_from_directory(dist, path)
            if path.startswith("assets/"):  # content-hashed, safe to cache forever
                resp.cache_control.max_age = 60 * 60 * 24 * 365
                resp.cache_control.immutable = True
            return resp
        if path.startswith("assets/") or "." in path.rsplit("/", 1)[-1]:
            abort(404)  # a missing static file must not fall back to index.html (MIME errors after redeploys)
        resp = send_from_directory(dist, "index.html")
        resp.cache_control.no_cache = True
        return resp

    _ensure_default_user()

    if app.config.get("SCHEDULER_ENABLED") and not app.config.get("TESTING"):
        # Avoid double-start under the werkzeug reloader parent process.
        if not app.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
            from .services.scheduler import start_scheduler

            start_scheduler(app)

    return app


def _ensure_default_user() -> None:
    from .db import session_scope
    from .models import User

    with session_scope() as s:
        if s.query(User).count() == 0:
            s.add(User(name="Me", avatar_color="#e8590c", settings={}))
