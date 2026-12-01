"""CSV export of a user's subscriptions."""
from __future__ import annotations

import csv
import io

from ..models import User
from .opml import _user_subscriptions, display_title

COLUMNS = ["title", "url", "site_url", "kind", "collections"]


def export_csv(session, user: User) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    w.writerow(COLUMNS)
    for s in _user_subscriptions(session, user):
        names = sorted((c.name for c in s.collections), key=str.lower)
        w.writerow([display_title(s), s.feed.url, s.feed.site_url or "", s.feed.kind or "article", ";".join(names)])
    return buf.getvalue()
