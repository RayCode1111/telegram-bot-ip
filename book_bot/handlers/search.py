"""Book-search command and free-text handlers."""

from __future__ import annotations

import asyncio
import shlex
import time
import uuid

from telegram.error import TelegramError

from book_bot import config, localization
from book_bot.handlers.common import busy_reply, language, maintenance_reply, metric
from book_bot.messaging import edit_text, reply_text
from book_bot.services.books import BookServiceError, search
from book_bot.ui.catalog import catalog_keyboard, catalog_text


async def _search(update, context, query: str) -> None:
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not message or not chat or not user:
        return
    lang = language(context, user)
    if await maintenance_reply(update, context, lang):
        return
    coordinator = context.application.bot_data["coordinator"]
    if await busy_reply(update, context, lang):
        return
    if not query.strip():
        await reply_text(update, context, localization.text(lang, "ask_title"))
        return
    if len(query) > config.MAX_QUERY_LENGTH:
        metric(context, "search", lang, "query_too_long")
        await reply_text(
            update,
            context,
            localization.text(lang, "query_too_long", maximum=config.MAX_QUERY_LENGTH),
        )
        return

    rejection = await coordinator.acquire(user.id)
    if rejection:
        metric(context, "search", lang, rejection)
        key = "busy" if rejection == "busy" else rejection
        await reply_text(update, context, localization.text(lang, key))
        return

    previous_message_id = context.user_data.pop("active_message_id", None)
    if previous_message_id:
        try:
            await context.bot.edit_message_reply_markup(
                chat_id=chat.id, message_id=previous_message_id, reply_markup=None
            )
        except TelegramError:
            pass

    started_at = time.monotonic()
    outcome = "provider_error"
    progress = None
    try:
        progress = await reply_text(
            update,
            context,
            localization.text(lang, "progress"),
            disable_web_page_preview=True,
        )
        books = await asyncio.wait_for(
            search(query), timeout=config.SEARCH_TOTAL_TIMEOUT_SECONDS
        )
        duration_ms = int((time.monotonic() - started_at) * 1000)
        current_lang = language(context, user)
        if not books:
            outcome = "no_results"
            await edit_text(progress, context, localization.text(current_lang, "no_matches"))
            metric(context, "search", current_lang, outcome, duration_ms)
            return

        search_id = uuid.uuid4().hex[:10]
        context.user_data["book_results"] = books
        context.user_data["book_search_id"] = search_id
        context.user_data["book_search_query"] = query
        context.user_data["book_owner"] = user.id
        outcome = "success"
        await edit_text(
            progress,
            context,
            catalog_text(current_lang, query, books),
            parse_mode="HTML",
            reply_markup=catalog_keyboard(current_lang, books, search_id),
            disable_web_page_preview=True,
        )
        context.user_data["active_message_id"] = progress.message_id
        metric(context, "search", current_lang, outcome, duration_ms)
    except BookServiceError as error:
        duration_ms = int((time.monotonic() - started_at) * 1000)
        metric(context, "search", language(context, user), "provider_error", duration_ms, reason=error.reason)
        await edit_text(
            progress,
            context,
            localization.text(language(context, user), "search_error"),
        )
    except TimeoutError:
        duration_ms = int((time.monotonic() - started_at) * 1000)
        metric(context, "search", language(context, user), "provider_error", duration_ms, reason="timeout")
        await edit_text(
            progress,
            context,
            localization.text(language(context, user), "search_error"),
        )
    except Exception:
        duration_ms = int((time.monotonic() - started_at) * 1000)
        metric(context, "search", language(context, user), "internal_error", duration_ms)
        raise
    finally:
        coordinator.release(user.id)


async def search_command(update, context) -> None:
    message, user = update.effective_message, update.effective_user
    if not message or not user:
        return
    lang = language(context, user)
    if await maintenance_reply(update, context, lang):
        return
    if await busy_reply(update, context, lang):
        return
    try:
        query = " ".join(shlex.split(message.text.partition(" ")[2])).strip()
    except ValueError:
        await reply_text(update, context, localization.text(lang, "usage_search"))
        return
    if not query:
        await reply_text(update, context, localization.text(lang, "usage_search"))
        return
    await _search(update, context, query)


async def handle_message(update, context) -> None:
    message, user = update.effective_message, update.effective_user
    if not message or not user:
        return
    lang = language(context, user)
    if await maintenance_reply(update, context, lang):
        return
    if await busy_reply(update, context, lang):
        return
    # Free text is transcripted, but only an explicit /search command starts
    # provider work. In particular, casual chat must not trigger book searches.
    return
