"""Environment-backed application settings."""

import os
from pathlib import Path

from dotenv import load_dotenv

APP_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(APP_ROOT / ".env")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
WEBHOOK_BASE_URL = os.getenv("BOT_WEBHOOK_BASE_URL", "").rstrip("/")
WEBHOOK_PATH = os.getenv("BOT_WEBHOOK_PATH", "telegram").strip("/")
WEBHOOK_SECRET_TOKEN = os.getenv("BOT_WEBHOOK_SECRET_TOKEN", "")
WEBHOOK_LISTEN = os.getenv("BOT_WEBHOOK_LISTEN", "0.0.0.0")
MAINTENANCE_MODE = os.getenv("BOT_MAINTENANCE", "false").strip().lower() in {
    "1", "true", "yes", "on"
}
ZLIBRARY_EAPI_DOMAIN = os.getenv("ZLIBRARY_EAPI_DOMAIN", "").strip()
DATA_DIR = Path(os.getenv("BOT_DATA_DIR", str(APP_ROOT / "data"))).expanduser()
if not DATA_DIR.is_absolute():
    DATA_DIR = APP_ROOT / DATA_DIR
DATABASE_PATH = Path(os.getenv("BOT_DATABASE_PATH", str(DATA_DIR / "bot_analytics.sqlite3"))).expanduser()
if not DATABASE_PATH.is_absolute():
    DATABASE_PATH = APP_ROOT / DATABASE_PATH
DATABASE_PATH = DATABASE_PATH.resolve()

def _bounded_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        return default
    return min(maximum, max(minimum, value))


def _bounded_float(name: str, default: float, minimum: float, maximum: float) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except ValueError:
        return default
    return min(maximum, max(minimum, value))


WEBHOOK_PORT = _bounded_int("PORT", 8080, 1, 65535)
WEBHOOK_MAX_CONNECTIONS = _bounded_int("BOT_WEBHOOK_MAX_CONNECTIONS", 16, 1, 100)
WEBHOOK_URL = f"{WEBHOOK_BASE_URL}/{WEBHOOK_PATH}" if WEBHOOK_BASE_URL and WEBHOOK_PATH else ""

SEARCH_TIMEOUT_SECONDS = _bounded_int("BOT_SEARCH_TIMEOUT_SECONDS", 180, 10, 600)
SEARCH_TOTAL_TIMEOUT_SECONDS = _bounded_int("BOT_SEARCH_TOTAL_TIMEOUT_SECONDS", 240, 10, 900)
DOWNLOAD_TIMEOUT_SECONDS = _bounded_int("BOT_DOWNLOAD_TIMEOUT_SECONDS", 2400, 60, 3600)
MAX_QUERY_LENGTH = _bounded_int("BOT_MAX_QUERY_LENGTH", 160, 1, 500)
MAX_CONCURRENT_SEARCHES = _bounded_int("BOT_MAX_CONCURRENT_SEARCHES", 3, 1, 10)
MAX_CONCURRENT_DOWNLOADS = _bounded_int("BOT_MAX_CONCURRENT_DOWNLOADS", 2, 1, 5)
MAX_CONCURRENT_UPDATES = _bounded_int("BOT_MAX_CONCURRENT_UPDATES", 16, 1, 64)
MAX_QUEUED_UPDATES = _bounded_int("BOT_MAX_QUEUED_UPDATES", 128, 1, 10000)
MAX_GLOBAL_SEARCHES_PER_MINUTE = _bounded_int("BOT_MAX_GLOBAL_SEARCHES_PER_MINUTE", 30, 1, 600)
MAX_GLOBAL_DOWNLOADS_PER_MINUTE = _bounded_int("BOT_MAX_GLOBAL_DOWNLOADS_PER_MINUTE", 12, 1, 300)
USER_DOWNLOADS_PER_24_HOURS = _bounded_int("BOT_USER_DOWNLOADS_PER_24_HOURS", 4, 1, 100)
MAX_TRACKED_SEARCH_USERS = _bounded_int("BOT_MAX_TRACKED_SEARCH_USERS", 20000, 100, 50000)
USER_SEARCHES_PER_MINUTE = _bounded_int("BOT_USER_SEARCHES_PER_MINUTE", 5, 1, 120)
USER_SEARCH_COOLDOWN_SECONDS = _bounded_float("BOT_USER_SEARCH_COOLDOWN_SECONDS", 2, 0, 300)
TRANSCRIPT_RETENTION_DAYS = _bounded_int("BOT_TRANSCRIPT_RETENTION_DAYS", 90, 1, 3650)
METRIC_RETENTION_DAYS = _bounded_int("BOT_METRIC_RETENTION_DAYS", 365, 1, 3650)
