"""Telegram send/edit wrappers that also persist assistant transcript entries."""

from __future__ import annotations

import logging

from book_bot.transcripts import record_message

logger = logging.getLogger(__name__)


def _record(context, user_id: int, chat_id: int, content: str, message_type: str = "text") -> None:
    try:
        record_message(
            context,
            user_id=user_id,
            chat_id=chat_id,
            role="assistant",
            message_type=message_type,
            content=content,
        )
    except Exception:
        logger.exception("Assistant transcript write failed")


async def reply_text(update, context, text: str, **kwargs):
    sent = await update.effective_message.reply_text(text, **kwargs)
    user, chat = update.effective_user, update.effective_chat
    if user and chat:
        _record(context, user.id, chat.id, text)
    return sent


async def send_text(context, chat_id: int, user_id: int, text: str, **kwargs):
    sent = await context.bot.send_message(chat_id=chat_id, text=text, **kwargs)
    _record(context, user_id, chat_id, text)
    return sent


async def edit_text(query, context, text: str, **kwargs):
    if hasattr(query, "edit_message_text"):
        edited = await query.edit_message_text(text, **kwargs)
        user_id = query.from_user.id if query.from_user else None
        chat_id = query.message.chat_id if query.message else None
    else:
        edited = await query.edit_text(text, **kwargs)
        user_id = context.user_data.get("_audit_user_id")
        chat_id = query.chat_id
    if user_id is not None and chat_id is not None:
        _record(context, user_id, chat_id, text, "edit")
    return edited


async def edit_media(query, context, media, *, caption: str, **kwargs):
    edited = await query.edit_message_media(media=media, **kwargs)
    if query.from_user and query.message:
        _record(context, query.from_user.id, query.message.chat_id, caption, "photo_card")
    return edited


async def reply_document(update, context, document, *, filename: str, caption: str):
    sent = await update.callback_query.message.reply_document(
        document=document, filename=filename, caption=caption
    )
    user, chat = update.effective_user, update.effective_chat
    if user and chat:
        _record(context, user.id, chat.id, f"{caption}\n[PDF sent: {filename}]", "document")
    return sent
