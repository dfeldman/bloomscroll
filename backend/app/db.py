"""Database plumbing. FROZEN CONTRACT.

Request code:      from app.db import db_session      (scoped session, removed on teardown)
Background code:   from app.db import session_scope   (with session_scope() as s: ...)
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, scoped_session, sessionmaker

from .models import Base


def fold_text(value):
    """Case- and accent-insensitive search key ("Über Café" -> "uber cafe").
    Registered in SQLite as bs_fold(); also used to fold search terms."""
    if value is None:
        return None
    import unicodedata

    decomposed = unicodedata.normalize("NFKD", str(value).casefold())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))

def fold_html(value):
    """bs_fold() of an HTML fragment's text (tags and entities removed) — for full-text search."""
    if not value:
        return ""
    import html
    import re

    return fold_text(html.unescape(re.sub(r"<[^>]+>", " ", value)))


_engine: Engine | None = None
SessionFactory = sessionmaker(expire_on_commit=False)
db_session: scoped_session[Session] = scoped_session(SessionFactory)


def init_engine(database_url: str) -> Engine:
    global _engine
    _engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False, "timeout": 30} if database_url.startswith("sqlite") else {},
    )

    if database_url.startswith("sqlite"):

        @event.listens_for(_engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _rec):  # pragma: no cover - trivial
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.close()
            dbapi_conn.create_function("bs_fold", 1, fold_text, deterministic=True)
            dbapi_conn.create_function("bs_fold_html", 1, fold_html, deterministic=True)

    SessionFactory.configure(bind=_engine)
    Base.metadata.create_all(_engine)
    return _engine


def get_engine() -> Engine:
    assert _engine is not None, "init_engine() not called"
    return _engine


@contextmanager
def session_scope() -> Iterator[Session]:
    """Independent session for background threads (scheduler, imports)."""
    s = SessionFactory()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
