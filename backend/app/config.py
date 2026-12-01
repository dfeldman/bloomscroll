import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/


class Config:
    DATA_DIR = Path(os.environ.get("BLOOMSCROLL_DATA_DIR", BASE_DIR / "data"))
    DATABASE_URL = os.environ.get("BLOOMSCROLL_DATABASE_URL", f"sqlite:///{DATA_DIR / 'bloomscroll.db'}")
    MEDIA_DIR = Path(os.environ.get("BLOOMSCROLL_MEDIA_DIR", DATA_DIR / "media"))
    FRONTEND_DIST = Path(os.environ.get("BLOOMSCROLL_FRONTEND_DIST", BASE_DIR.parent / "frontend" / "dist"))
    SCHEDULER_ENABLED = os.environ.get("BLOOMSCROLL_SCHEDULER", "1") == "1"
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024  # uploads (artwork, OPML)
    USER_AGENT = "BloomScroll/1.0 (+self-hosted feed reader)"
    FETCH_TIMEOUT = 20  # seconds
    TESTING = False

    # Defaults for global settings (Setting table overrides these)
    DEFAULT_SYSTEM_SETTINGS = {
        "default_fetch_interval_minutes": 60,
        "retention_days": 30,
        "min_items_per_feed": 10,  # never expire below this many newest items per feed
        "expire_unread": True,  # if False, unread items are never expired
        "max_concurrent_fetches": 4,
        # AI (OpenRouter / any OpenAI-compatible /chat/completions endpoint)
        "ai_enabled": False,
        "ai_base_url": os.environ.get("BLOOMSCROLL_AI_BASE_URL", "https://openrouter.ai/api/v1"),
        "ai_api_key": os.environ.get("BLOOMSCROLL_AI_API_KEY", ""),  # never returned unmasked by the API
        "ai_model": os.environ.get("BLOOMSCROLL_AI_MODEL", "anthropic/claude-haiku-5.5"),
        "ai_auto_tag": True,  # tag new items in the background when ai_enabled
        "ai_auto_summarize": False,  # summarize new items in the background when ai_enabled
        "ai_max_tags_per_item": 5,
    }


class TestConfig(Config):
    TESTING = True
    SCHEDULER_ENABLED = False
