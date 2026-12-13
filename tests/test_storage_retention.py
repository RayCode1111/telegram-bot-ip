import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from book_bot import config
from book_bot.storage import Store


class StorageRetentionTests(unittest.TestCase):
    def test_pruning_removes_old_transcripts_and_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "analytics.sqlite3"
            with patch.object(config, "TRANSCRIPT_RETENTION_DAYS", 1), patch.object(
                config, "METRIC_RETENTION_DAYS", 1
            ):
                store = Store(database_path)
                store.record_message(
                    user_id=1,
                    chat_id=1,
                    role="user",
                    message_type="text",
                    content="old transcript",
                    language="en",
                    update_id=1,
                )
                store.record_metric("search", "en", "success")
                old_time = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(
                    timespec="seconds"
                )
                with sqlite3.connect(database_path) as connection:
                    connection.execute("UPDATE messages SET created_at = ?", (old_time,))
                    connection.execute("UPDATE metrics SET created_at = ?", (old_time,))

                store._prune_expired(force=True)

            with sqlite3.connect(database_path) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 0)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM metrics").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
