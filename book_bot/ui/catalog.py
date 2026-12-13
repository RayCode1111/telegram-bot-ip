"""Catalog and detail-card presentation."""

from __future__ import annotations

import html
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from book_bot import localization
from book_bot.services.books import book_author


def truncate(value: object, maximum: int) -> str:
    value = str(value or "—").strip()
    return value if len(value) <= maximum else value[: maximum - 1].rstrip() + "…"


def format_size(book: dict) -> str:
    size_mb = book.get("size_mb")
    if isinstance(size_mb, (int, float)):
        return f"{size_mb:.1f} MB"
    raw = book.get("size")
    if isinstance(raw, (int, float)) or (isinstance(raw, str) and raw.strip().isdigit()):
        size_bytes = float(raw)
        if size_bytes >= 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
        if size_bytes >= 1024:
            return f"{size_bytes / 1024:.0f} KB"
        return f"{int(size_bytes)} B"
    return truncate(raw, 24) if raw else ""


def catalog_text(language: str, query: str, books: list[dict]) -> str:
    rows = [
        f"<b>{localization.text(language, 'catalog_heading', query=html.escape(truncate(query, 100)))}</b>"
    ]
    for index, book in enumerate(books):
        title = html.escape(truncate(book.get("title") or book.get("name") or "Untitled", 100))
        author = html.escape(
            truncate(book_author(book, localization.text(language, "author_missing")), 72)
        )
        year = html.escape(truncate(book.get("year") or "—", 12))
        language_label = html.escape(truncate(book.get("language") or "—", 28))
        rows.append(
            f"\n<b>{index} · {title}</b>\n"
            f"{author} · {year} · {language_label} · PDF "
            f"{format_size(book) or localization.text(language, 'size_missing')}"
        )
    rows.append(f"\n\n{localization.text(language, 'catalog_hint')}")
    return "\n".join(rows)


def catalog_keyboard(language: str, books: list[dict], search_id: str) -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(
            f"{index} · {truncate(book.get('title') or 'Book', 22)}",
            callback_data=f"pick:{search_id}:{index}",
        )
        for index, book in enumerate(books)
    ]
    return InlineKeyboardMarkup(
        [buttons[index : index + 2] for index in range(0, len(buttons), 2)]
    )


def details_text(language: str, book: dict, index: int) -> str:
    return localization.text(
        language,
        "book_detail",
        index=index,
        title=html.escape(truncate(book.get("title") or book.get("name") or "Untitled", 200)),
        author=html.escape(
            truncate(book_author(book, localization.text(language, "author_missing")), 140)
        ),
        year=html.escape(truncate(book.get("year") or localization.text(language, "metadata_missing"), 24)),
        language=html.escape(truncate(book.get("language") or localization.text(language, "metadata_missing"), 48)),
        size=html.escape(format_size(book) or localization.text(language, "size_missing")),
    )


def details_keyboard(language: str, search_id: str, index: int, delivered: bool = False):
    primary_key = "sent_button" if delivered else "download_button"
    primary_action = "done" if delivered else "get"
    primary = InlineKeyboardButton(
        localization.text(language, primary_key),
        callback_data=f"{primary_action}:{search_id}:{index}",
    )
    back = InlineKeyboardButton(
        localization.text(language, "back_button"),
        callback_data=f"back:{search_id}",
    )
    return InlineKeyboardMarkup([[primary], [back]])


def preparing_keyboard(language: str, search_id: str, index: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    localization.text(language, "preparing_button"),
                    callback_data=f"done:{search_id}:{index}",
                )
            ],
            [
                InlineKeyboardButton(
                    localization.text(language, "back_button"),
                    callback_data=f"back:{search_id}",
                )
            ],
        ]
    )
