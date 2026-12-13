"""Search ranking, provider calls, and PDF acquisition."""

from __future__ import annotations

import asyncio
import logging
import re
import tempfile
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from book_bot import config
from book_bot.services.zlibrary_provider import ProviderError, open_provider

logger = logging.getLogger(__name__)


class BookServiceError(RuntimeError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def normalize(text: object) -> str:
    value = str(text or "").casefold().replace("đ", "d")
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value).split())


def book_author(book: dict, missing: str = "Author not listed") -> str:
    author = book.get("author") or book.get("authors") or missing
    if isinstance(author, list):
        author = ", ".join(
            str(item.get("name") or item.get("author") or "")
            if isinstance(item, dict)
            else str(item)
            for item in author
        )
    return str(author)


def title_score(query: str, title: object) -> float:
    wanted, found = normalize(query), normalize(title)
    if not wanted or not found:
        return 0.0
    if wanted == found:
        return 1.0
    if wanted in found or found in wanted:
        return 0.94
    wanted_words, found_words = set(wanted.split()), set(found.split())
    overlap = len(wanted_words & found_words)
    precision = overlap / len(found_words) if found_words else 0.0
    recall = overlap / len(wanted_words) if wanted_words else 0.0
    token_f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return 0.55 * token_f1 + 0.45 * SequenceMatcher(None, wanted, found).ratio()


def _pdf_rows(result: dict) -> list[dict]:
    return [
        book
        for book in result.get("books", [])
        if isinstance(book, dict)
        and str(book.get("extension", "")).strip().lower().lstrip(".") == "pdf"
    ]


def rank_and_deduplicate(query: str, books: list[dict]) -> list[dict]:
    ranked, seen = [], set()
    for book in books:
        title = book.get("title") or book.get("name") or ""
        title_key = normalize(title)
        author_key = " ".join(sorted(normalize(book_author(book)).split()))
        key = title_key, author_key
        if not title_key or key in seen:
            continue
        seen.add(key)
        score = title_score(query, title)
        if score >= 0.40:
            ranked.append((score, book))
    ranked.sort(
        key=lambda item: (
            item[0],
            bool(item[1].get("cover") or item[1].get("cover_url")),
            str(item[1].get("year") or ""),
        ),
        reverse=True,
    )
    return [book for _, book in ranked[:10]]


async def search(query: str) -> list[dict]:
    books: list[dict] = []
    provider = None
    try:
        provider = await open_provider(config.SEARCH_TIMEOUT_SECONDS)
        try:
            exact = await provider.search(query, exact=True)
            books = rank_and_deduplicate(query, _pdf_rows({"books": exact}))
        except ProviderError as error:
            if str(error) == "authentication_failed":
                raise
            logger.info("Exact search failed; trying broad search")

        if len(books) < 10:
            broad = await provider.search(query, exact=False)
            books = rank_and_deduplicate(query, books + _pdf_rows({"books": broad}))
        return books
    except ProviderError as error:
        raise BookServiceError(str(error)) from error
    except TimeoutError as error:
        raise BookServiceError("timeout") from error
    finally:
        if provider:
            await provider.close()


def safe_pdf_filename(book: dict) -> str:
    title = str(book.get("title") or book.get("name") or "book")
    author = book_author(book)
    year = str(book.get("year") or "")
    raw = "_".join(value for value in (title, author, year) if value and value != "Author not listed")
    normalized = unicodedata.normalize("NFC", raw)
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", normalized)
    safe = re.sub(r"\s+", " ", safe).strip(" ._")
    if len(safe) > 150:
        safe = safe[:150].rstrip(" ._")
    return f"{safe or 'book'}.pdf"


async def download_pdf(book: dict) -> tuple[tempfile.TemporaryDirectory, Path]:
    temp_dir = tempfile.TemporaryDirectory(prefix="zlib-telegram-")
    provider = None
    try:
        provider = await open_provider(config.DOWNLOAD_TIMEOUT_SECONDS)
        path = await asyncio.wait_for(
            provider.download(book, temp_dir.name, safe_pdf_filename(book)),
            timeout=config.DOWNLOAD_TIMEOUT_SECONDS,
        )
        path = Path(path).resolve()
        temp_root = Path(temp_dir.name).resolve()
        if not path.is_relative_to(temp_root):
            raise BookServiceError("invalid_path")
        if not path.is_file() or path.suffix.lower() != ".pdf":
            raise BookServiceError("not_pdf")
        with path.open("rb") as document:
            if document.read(5) != b"%PDF-":
                raise BookServiceError("invalid_pdf")
        return temp_dir, path
    except ProviderError as error:
        temp_dir.cleanup()
        raise BookServiceError(str(error)) from error
    except TimeoutError as error:
        temp_dir.cleanup()
        raise BookServiceError("timeout") from error
    except BaseException:
        temp_dir.cleanup()
        raise
    finally:
        if provider:
            await provider.close()
