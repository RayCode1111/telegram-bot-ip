import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from book_bot import config
from book_bot.storage import Store


class StorageRetentionTests(unittest.TestCase):
    def test_unique_user_count_and_rolling_download_limit(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(
            config, "USER_DOWNLOADS_PER_24_HOURS", 4
        ):
            store = Store(Path(directory) / "analytics.sqlite3")
            for update_id in (1, 2):
                store.record_message(
                    user_id=101,
                    chat_id=101,
                    role="user",
                    message_type="text",
                    content="hello",
                    language="en",
                    update_id=update_id,
                )
            store.record_message(
                user_id=202,
                chat_id=202,
                role="user",
                message_type="text",
                content="hello",
                language="en",
                update_id=3,
            )
            self.assertEqual(store.user_count(), 2)

            reservations = [store.reserve_pdf_download(101) for _ in range(4)]
            self.assertTrue(all(reservation is not None for reservation in reservations))
            self.assertIsNone(store.reserve_pdf_download(101))
            store.complete_pdf_download(reservations[0])
            store.release_pdf_download(reservations[1])
            self.assertIsNotNone(store.reserve_pdf_download(101))
            self.assertIsNotNone(store.reserve_pdf_download(202))

    def test_download_records_outside_rolling_window_do_not_count(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "analytics.sqlite3")
            reservation = store.reserve_pdf_download(101)
            store.complete_pdf_download(reservation)
            old_time = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat(
                timespec="seconds"
            )
            with sqlite3.connect(store.path) as connection:
                connection.execute(
                    "UPDATE pdf_downloads SET created_at=? WHERE id=?", (old_time, reservation)
                )
            self.assertIsNotNone(store.reserve_pdf_download(101))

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
