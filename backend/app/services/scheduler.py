"""Background scheduler: refresh due feeds every minute, expire items hourly."""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select

from ..models import Feed, utcnow

log = logging.getLogger(__name__)

_scheduler = None
_lock = threading.Lock()
_state: dict = {"last_refresh_at": None, "last_expiry_at": None}
_app = None


def _naive_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def refresh_due_feeds() -> int:
    """Queue every feed whose next_fetch_at is null or in the past. Returns count queued."""
    from ..db import session_scope
    from . import fetcher

    def run() -> int:
        now = utcnow()
        with session_scope() as s:
            ids = list(
                s.execute(
                    select(Feed.id)
                    .where(or_(Feed.next_fetch_at.is_(None), Feed.next_fetch_at <= now))
                    .order_by(Feed.next_fetch_at)
                ).scalars()
            )
        _state["last_refresh_at"] = now
        if not ids:  # NB: refresh_feeds_async(None) would mean *all* feeds
            return 0
        return fetcher.refresh_feeds_async(ids)

    try:
        if _app is not None:
            with _app.app_context():
                return run()
        return run()
    except Exception:  # noqa: BLE001 - keep the scheduler alive
        log.exception("scheduled refresh failed")
        return 0


def run_expiry() -> int:
    from ..db import session_scope
    from .expiry import expire_items

    def run() -> int:
        with session_scope() as s:
            n = expire_items(s)
        _state["last_expiry_at"] = utcnow()
        return n

    try:
        if _app is not None:
            with _app.app_context():
                return run()
        return run()
    except Exception:  # noqa: BLE001
        log.exception("scheduled expiry failed")
        return 0


def start_scheduler(app) -> None:
    """APScheduler BackgroundScheduler: every minute refresh due feeds, hourly expiry."""
    global _scheduler, _app
    from apscheduler.schedulers.background import BackgroundScheduler

    from . import fetcher

    with _lock:
        _app = app
        fetcher.set_app(app)
        if _scheduler is not None and _scheduler.running:
            return
        sched = BackgroundScheduler(daemon=True, timezone=timezone.utc,
                                    job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 120})
        now = datetime.now(timezone.utc)
        sched.add_job(refresh_due_feeds, "interval", seconds=60, id="refresh_due_feeds",
                      next_run_time=now + timedelta(seconds=5), replace_existing=True)
        sched.add_job(run_expiry, "interval", hours=1, id="expire_items",
                      next_run_time=now + timedelta(hours=1), replace_existing=True)
        sched.add_job(run_expiry, "date", run_date=now + timedelta(minutes=2), id="expire_items_startup",
                      replace_existing=True)
        sched.start()
        _scheduler = sched
        log.info("BloomScroll scheduler started")

    # AI work queued by a previous process lived only in memory: pick it up again.
    try:
        from . import ai

        threading.Thread(target=ai.resume_pending, name="bloomscroll-ai-resume", daemon=True).start()
    except Exception:  # noqa: BLE001
        log.warning("could not resume pending AI work", exc_info=True)


def stop_scheduler() -> None:
    global _scheduler
    with _lock:
        if _scheduler is not None:
            try:
                _scheduler.shutdown(wait=False)
            except Exception:  # pragma: no cover
                pass
            _scheduler = None


def scheduler_status() -> dict:
    """{running, last_refresh_at, last_expiry_at, next_refresh_at} (naive UTC datetimes or None)."""
    sched = _scheduler
    running = bool(sched is not None and sched.running)
    next_refresh = None
    if running:
        try:
            job = sched.get_job("refresh_due_feeds")
            next_refresh = _naive_utc(job.next_run_time) if job else None
        except Exception:  # pragma: no cover
            next_refresh = None
    return {
        "running": running,
        "last_refresh_at": _state.get("last_refresh_at"),
        "last_expiry_at": _state.get("last_expiry_at"),
        "next_refresh_at": next_refresh,
    }
