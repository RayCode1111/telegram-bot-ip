"""SQLite storage for transcript history, language preferences, and metrics."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from book_bot import config

logger = logging.getLogger(__name__)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, database_path: Path):
        self.path = Path(database_path)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            self.path.parent.chmod(0o700)
        except OSError:
            pass
        self._key_path = self.path.with_suffix(self.path.suffix + ".key")
        self._identity_key = self._load_identity_key()
        self._last_prune = 0.0
        try:
            self._key_path.chmod(0o600)
        except OSError:
            pass
        self._initialize()
        self._prune_expired(force=True)

    def _prune_expired(self, *, force: bool = False) -> None:
        now = time.monotonic()
        if not force and now - self._last_prune < 24 * 60 * 60:
            return
        transcript_cutoff = (datetime.now(timezone.utc) - timedelta(
            days=config.TRANSCRIPT_RETENTION_DAYS
        )).isoformat(timespec="seconds")
        metric_cutoff = (datetime.now(timezone.utc) - timedelta(
            days=config.METRIC_RETENTION_DAYS
        )).isoformat(timespec="seconds")
        try:
            with closing(self._connect()) as connection, connection:
                connection.execute("DELETE FROM messages WHERE created_at < ?", (transcript_cutoff,))
                connection.execute("DELETE FROM metrics WHERE created_at < ?", (metric_cutoff,))
            self._last_prune = now
        except sqlite3.Error:
            # Retention maintenance must not prevent the bot from serving updates.
            logger.exception("Could not prune expired transcript and metric rows")

    def _load_identity_key(self) -> bytes:
        try:
            key = self._key_path.read_bytes()
            if len(key) >= 32:
                return key
        except FileNotFoundError:
            pass
        key = secrets.token_bytes(32)
        try:
            descriptor = os.open(self._key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            existing = self._key_path.read_bytes()
            if len(existing) >= 32:
                return existing
            descriptor = os.open(self._key_path, os.O_WRONLY | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "wb") as key_file:
            key_file.write(key)
        return key

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=5000")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    update_id INTEGER UNIQUE,
                    conversation_key TEXT NOT NULL,
                    user_key TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    message_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    language TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_messages_conversation_time
                    ON messages(conversation_key, created_at, id);
                CREATE INDEX IF NOT EXISTS idx_messages_user_time
                    ON messages(user_key, created_at);

                CREATE TABLE IF NOT EXISTS user_preferences (
                    user_key TEXT PRIMARY KEY,
                    language TEXT NOT NULL CHECK(language IN ('en', 'vi')),
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event TEXT NOT NULL,
                    language TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    duration_ms INTEGER,
                    created_at TEXT NOT NULL,
                    details_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_metrics_time ON metrics(created_at);
                """
            )
        try:
            self.path.chmod(0o600)
        except OSError:
            pass

    def _digest(self, value: str) -> str:
        return hmac.new(self._identity_key, value.encode("utf-8"), hashlib.sha256).hexdigest()

    def user_key(self, user_id: int) -> str:
        return self._digest(f"user:{user_id}")

    def conversation_key(self, user_id: int, chat_id: int) -> str:
        return self._digest(f"conversation:{user_id}:{chat_id}")

    def record_message(
        self,
        *,
        user_id: int,
        chat_id: int,
        role: str,
        message_type: str,
        content: str,
        language: str,
        update_id: int | None = None,
    ) -> None:
        self._prune_expired()
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """INSERT OR IGNORE INTO messages
                (update_id, conversation_key, user_key, role, message_type, content, language, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    update_id,
                    self.conversation_key(user_id, chat_id),
                    self.user_key(user_id),
                    role,
                    message_type,
                    content,
                    language,
                    utc_now(),
                ),
            )

    def record_metric(
        self,
        event: str,
        language: str,
        outcome: str,
        duration_ms: int | None = None,
        details: dict | None = None,
    ) -> None:
        # Details must contain operational categories only, never query/message text.
        self._prune_expired()
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """INSERT INTO metrics(event, language, outcome, duration_ms, created_at, details_json)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    event,
                    language,
                    outcome,
                    duration_ms,
                    utc_now(),
                    json.dumps(details or {}, ensure_ascii=False, sort_keys=True),
                ),
            )

    def get_language(self, user_id: int) -> str | None:
        with closing(self._connect()) as connection, connection:
            row = connection.execute(
                "SELECT language FROM user_preferences WHERE user_key = ?",
                (self.user_key(user_id),),
            ).fetchone()
        return row["language"] if row else None

    def set_language(self, user_id: int, language: str) -> None:
        if language not in {"en", "vi"}:
            raise ValueError("language must be 'en' or 'vi'")
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """INSERT INTO user_preferences(user_key, language, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_key) DO UPDATE SET language=excluded.language, updated_at=excluded.updated_at""",
                (self.user_key(user_id), language, utc_now()),
            )


class NullStore:
    """Fallback that keeps search service available if local analytics storage fails."""

    @staticmethod
    def record_message(**_kwargs) -> None:
        return None

    @staticmethod
    def record_metric(**_kwargs) -> None:
        return None

    @staticmethod
    def get_language(_user_id: int) -> None:
        return None

    @staticmethod
    def set_language(_user_id: int, _language: str) -> None:
        return None
