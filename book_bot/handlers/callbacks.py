"""Inline language, catalog, detail-card, and PDF-download callbacks."""

from __future__ import annotations

import asyncio
import logging
import time

from telegram import InputMediaPhoto
from telegram.constants import ChatAction
from telegram.error import BadRequest, TelegramError

from book_bot import config
from book_bot import localization
from book_bot.handlers.common import language, maintenance_reply, metric
from book_bot.handlers.commands import set_user_command_menu
from book_bot.messaging import edit_media, edit_text, reply_document, reply_text, send_text
from book_bot.services.books import BookServiceError, download_pdf, safe_pdf_filename
from book_bot.ui.catalog import (
    catalog_keyboard,
    catalog_text,
    details_keyboard,
    details_text,
    preparing_keyboard,
)

logger = logging.getLogger(__name__)


async def _language_callback(update, context, query) -> None:
    user = update.effective_user
    chosen = query.data.partition(":")[2]
    if chosen not in {"en", "vi"}:
        await query.answer(localization.text(language(context, user), "language_invalid"), show_alert=True)
        return
    context.user_data["language"] = chosen
    try:
        context.application.bot_data["store"].set_language(user.id, chosen)
    except Exception:
        logger.exception("Could not persist language preference")
    await query.answer(localization.text(chosen, "language_changed"))
    await set_user_command_menu(context, update.effective_chat, chosen)
    metric(context, "language_change", chosen, "success")
    try:
        await edit_text(
            query,
            context,
            localization.text(chosen, "language_changed"),
            reply_markup=None,
        )
    except TelegramError:
        pass


async def _select_book(update, context, query, lang: str, action: str, search_id: str, index: int) -> None:
    user = update.effective_user
    chat = update.effective_chat
    books = context.user_data.get("book_results", [])
    if (
        context.user_data.get("book_owner") != user.id
        or context.user_data.get("book_search_id") != search_id
        or not 0 <= index < len(books)
    ):
        await query.answer(localization.text(lang, "search_expired"), show_alert=True)
        return
    book = books[index]

    if action == "pick":
        metric(context, "result_selection", lang, "selected", position=index)
        await query.answer()
        cover = book.get("cover") or book.get("cover_url")
        card = details_text(lang, book, index)
        keyboard = details_keyboard(lang, search_id, index)
        try:
            if isinstance(cover, str) and cover.startswith(("https://", "http://")):
                await edit_media(
                    query,
                    context,
                    InputMediaPhoto(media=cover, caption=card, parse_mode="HTML"),
                    caption=card,
                    reply_markup=keyboard,
                )
            else:
                await edit_text(query, context, card, parse_mode="HTML", reply_markup=keyboard)
        except BadRequest:
            # Edit the same message as text instead of sending a duplicate result.
            try:
                await edit_text(query, context, card, parse_mode="HTML", reply_markup=keyboard)
            except TelegramError:
                await reply_text(update, context, localization.text(lang, "pick_error"))
                return
        context.user_data["book_flow"] = "details"
        context.user_data["active_message_id"] = query.message.message_id
        return

    if action == "back":
        await query.answer()
        if query.message.photo:
            try:
                await query.message.delete()
            except TelegramError:
                pass
            sent = await send_text(
                context,
                chat.id,
                user.id,
                catalog_text(lang, context.user_data.get("book_search_query", ""), books),
                parse_mode="HTML",
                reply_markup=catalog_keyboard(lang, books, search_id),
                disable_web_page_preview=True,
            )
            context.user_data["active_message_id"] = sent.message_id
        else:
            await edit_text(
                query,
                context,
                catalog_text(lang, context.user_data.get("book_search_query", ""), books),
                parse_mode="HTML",
                reply_markup=catalog_keyboard(lang, books, search_id),
                disable_web_page_preview=True,
            )
        context.user_data["book_flow"] = "results"
        return

    if action == "done":
        await query.answer(localization.text(lang, "sent_button"))
        return

    if action != "get":
        await query.answer()
        return
    if context.user_data.get("download_busy"):
        await query.answer(localization.text(lang, "already_preparing"))
        return
    if str(book.get("extension", "")).strip().lower().lstrip(".") != "pdf":
        await query.answer(localization.text(lang, "pdf_only"), show_alert=True)
        return

    store = context.application.bot_data["store"]
    try:
        reservation_id = store.reserve_pdf_download(user.id)
    except Exception:
        logger.exception("Could not reserve the user's PDF download allowance")
        await query.answer(localization.text(lang, "download_limit_unavailable"), show_alert=True)
        return
    if reservation_id is None:
        await query.answer(
            localization.text(lang, "download_limit", maximum=config.USER_DOWNLOADS_PER_24_HOURS),
            show_alert=True,
        )
        metric(context, "pdf_delivery", lang, "user_limit")
        return

    coordinator = context.application.bot_data["coordinator"]
    if not coordinator.admit_download():
        store.release_pdf_download(reservation_id)
        await query.answer(localization.text(lang, "service_busy"), show_alert=True)
        metric(context, "pdf_delivery", lang, "service_busy")
        return

    # Set this before the first await so simultaneous button taps cannot start
    # multiple downloads for the same user.
    context.user_data["download_busy"] = True
    context.user_data.pop("download_busy_notice", None)
    active_search_id = search_id
    active_owner = user.id
    semaphore: asyncio.Semaphore = context.application.bot_data["download_semaphore"]
    started_at = time.monotonic()
    acquired = False
    delivery_succeeded = False
    try:
        await query.answer()
        try:
            await asyncio.wait_for(semaphore.acquire(), timeout=2)
        except TimeoutError:
            await reply_text(update, context, localization.text(lang, "service_busy"))
            metric(context, "pdf_delivery", lang, "service_busy")
            return
        acquired = True
        await query.edit_message_reply_markup(
            reply_markup=preparing_keyboard(lang, search_id, index)
        )
        await chat.send_action(ChatAction.UPLOAD_DOCUMENT)
        temp_dir, path = await download_pdf(book)
        try:
            if (
                context.user_data.get("book_search_id") != active_search_id
                or context.user_data.get("book_owner") != active_owner
            ):
                return
            filename = safe_pdf_filename(book)
            caption = str(book.get("title") or "PDF")[:900]
            with path.open("rb") as document:
                await reply_document(
                    update,
                    context,
                    document,
                    filename=filename,
                    caption=caption,
                )
            delivery_succeeded = True
            store.complete_pdf_download(reservation_id)
        finally:
            temp_dir.cleanup()

        if context.user_data.get("book_search_id") == active_search_id:
            try:
                await query.edit_message_reply_markup(
                    reply_markup=details_keyboard(lang, search_id, index, delivered=True)
                )
            except TelegramError:
                pass
            await send_text(
                context,
                chat.id,
                user.id,
                localization.text(lang, "download_done"),
            )
        duration = int((time.monotonic() - started_at) * 1000)
        metric(context, "pdf_delivery", lang, "success", duration)
    except BookServiceError as error:
        logger.warning("PDF acquisition failed: %s", error.reason)
        metric(context, "pdf_delivery", lang, "failed", reason=error.reason)
        if context.user_data.get("book_search_id") == active_search_id:
            await reply_text(update, context, localization.text(lang, "download_error"))
            await query.edit_message_reply_markup(
                reply_markup=details_keyboard(lang, search_id, index)
            )
    except TelegramError:
        logger.exception("Telegram could not deliver the selected PDF")
        metric(context, "pdf_delivery", lang, "telegram_error")
        if context.user_data.get("book_search_id") == active_search_id:
            await reply_text(update, context, localization.text(lang, "telegram_error"))
    except Exception:
        logger.exception("Unexpected PDF delivery failure")
        metric(context, "pdf_delivery", lang, "internal_error")
        if context.user_data.get("book_search_id") == active_search_id:
            await reply_text(update, context, localization.text(lang, "download_error"))
    finally:
        if acquired:
            semaphore.release()
        if not delivery_succeeded:
            try:
                store.release_pdf_download(reservation_id)
            except Exception:
                logger.exception("Could not release the user's PDF download reservation")
        context.user_data["download_busy"] = False


async def handle_callback(update, context) -> None:
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return
    data = query.data or ""
    if data.startswith("language:"):
        await _language_callback(update, context, query)
        return

    lang = language(context, user)
    if await maintenance_reply(update, context, lang):
        await query.answer()
        return
    if context.application.bot_data["coordinator"].is_active(user.id):
        await query.answer(localization.text(lang, "busy"), show_alert=True)
        return
    try:
        parts = data.split(":")
        action, search_id = parts[:2]
        index = int(parts[2]) if len(parts) > 2 else None
    except (ValueError, IndexError):
        await query.answer(localization.text(lang, "button_expired"), show_alert=True)
        return

    if action == "back":
        await _select_book(update, context, query, lang, action, search_id, 0)
        return
    if index is None:
        await query.answer(localization.text(lang, "button_expired"), show_alert=True)
        return
    await _select_book(update, context, query, lang, action, search_id, index)
