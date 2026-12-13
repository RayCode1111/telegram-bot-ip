import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from book_bot import config
from book_bot.services import books
from book_bot.services.coordinator import SearchCoordinator


class SearchCoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def test_active_user_is_rejected_without_starting_another_search(self):
        coordinator = SearchCoordinator()

        self.assertIsNone(await coordinator.acquire(101))
        self.assertEqual(await coordinator.acquire(101), "busy")

        coordinator.release(101)

    async def test_global_search_rate_limit_covers_multiple_users(self):
        with patch.object(config, "MAX_GLOBAL_SEARCHES_PER_MINUTE", 1):
            coordinator = SearchCoordinator()
            self.assertIsNone(await coordinator.acquire(101))
            coordinator.release(101)

            self.assertEqual(await coordinator.acquire(202), "service_busy")

    def test_global_download_rate_limit_covers_multiple_users(self):
        with patch.object(config, "MAX_GLOBAL_DOWNLOADS_PER_MINUTE", 1):
            coordinator = SearchCoordinator()
            self.assertTrue(coordinator.admit_download())
            self.assertFalse(coordinator.admit_download())


class DownloadCleanupTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancel_during_acquisition_removes_temporary_directory(self):
        created: list[Path] = []
        original_temporary_directory = tempfile.TemporaryDirectory

        def make_temporary_directory(*args, **kwargs):
            directory = original_temporary_directory(*args, **kwargs)
            created.append(Path(directory.name))
            return directory

        async def wait_forever(*_args, **_kwargs):
            await asyncio.Event().wait()

        with (
            patch.object(books.tempfile, "TemporaryDirectory", side_effect=make_temporary_directory),
            patch.object(books, "open_provider", side_effect=wait_forever),
        ):
            task = asyncio.create_task(books.download_pdf({"title": "Test"}))
            await asyncio.sleep(0)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        self.assertEqual(len(created), 1)
        self.assertFalse(created[0].exists())

    async def test_provider_cannot_return_a_pdf_outside_its_temp_directory(self):
        created: list[Path] = []
        original_temporary_directory = tempfile.TemporaryDirectory
        outside_directory = tempfile.TemporaryDirectory()
        outside_pdf = Path(outside_directory.name) / "outside.pdf"
        outside_pdf.write_bytes(b"%PDF-test")

        def make_temporary_directory(*args, **kwargs):
            directory = original_temporary_directory(*args, **kwargs)
            created.append(Path(directory.name))
            return directory

        class Provider:
            async def download(self, *_args, **_kwargs):
                return outside_pdf

            async def close(self):
                return None

        async def open_fake_provider(*_args, **_kwargs):
            return Provider()

        try:
            with (
                patch.object(books.tempfile, "TemporaryDirectory", side_effect=make_temporary_directory),
                patch.object(books, "open_provider", side_effect=open_fake_provider),
            ):
                with self.assertRaises(books.BookServiceError) as raised:
                    await books.download_pdf({"title": "Test"})
            self.assertEqual(raised.exception.reason, "invalid_path")
            self.assertFalse(created[0].exists())
            self.assertTrue(outside_pdf.exists())
        finally:
            outside_directory.cleanup()


if __name__ == "__main__":
    unittest.main()
