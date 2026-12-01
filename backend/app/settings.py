"""Global system settings (Setting table over Config.DEFAULT_SYSTEM_SETTINGS). FROZEN CONTRACT."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from .config import Config
from .models import Setting


def get_system_settings(session: Session) -> dict[str, Any]:
    out = dict(Config.DEFAULT_SYSTEM_SETTINGS)
    for row in session.query(Setting).all():
        out[row.key] = row.value
    return out


def get_system_setting(session: Session, key: str) -> Any:
    row = session.get(Setting, key)
    return row.value if row else Config.DEFAULT_SYSTEM_SETTINGS.get(key)


def update_system_settings(session: Session, patch: dict[str, Any]) -> dict[str, Any]:
    """Only known keys are accepted; unknown keys raise KeyError."""
    for key, value in patch.items():
        if key not in Config.DEFAULT_SYSTEM_SETTINGS:
            raise KeyError(key)
        row = session.get(Setting, key)
        if row is None:
            session.add(Setting(key=key, value=value))
        else:
            row.value = value
    session.flush()
    return get_system_settings(session)
