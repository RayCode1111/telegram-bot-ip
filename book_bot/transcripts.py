"""Transcript capture and operational metric recording."""

from __future__ import annotations

import html
import logging
import re

from book_bot.localization import language_for

logger = logging.getLogger(__name__)
_HTML_TAG = re.compile(r"<[^>]+>")
_SECRET_PATTERNS = [
    re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{30,}\b"),  # Telegram bot tokens
    re.compile(r"(?i)\b(api[_ -]?key|access[_ -]?token|password|passwd|secret)\s*[:=]\s*\S+"),
]


def clean_transcript_text(value: str, role: str) -> str:
    if role == "assistant":
        value = _HTML_TAG.sub("", value)
        value = html.unescape(value)
    for pattern in _SECRET_PATTERNS:
        value = pattern.sub("[REDACTED SECRET]", value)
    return value


def _language(context, user=None) -> str:
    store = context.application.bot_data.get("store")
    return language_for(
        context.user_data,
        getattr(user, "id", None),
        store,
        getattr(user, "language_code", None),
    )


def record_message(
    context,
    *,
    user_id: int,
    chat_id: int,
    role: str,
    message_type: str,
    content: str,
    language: str | None = None,
    update_id: int | None = None,
) -> None:
    try:
        context.application.bot_data["store"].record_message(
            user_id=user_id,
            chat_id=chat_id,
            role=role,
            message_type=message_type,
            content=clean_transcript_text(content, role),
            language=language or _language(context),
            update_id=update_id,
        )
    except Exception:
        # Transcript storage outages never interrupt normal bot service.
        logger.exception("Could not record a transcript message")


async def record_incoming(update, context) -> None:
    user = update.effective_user
    chat = update.effective_chat
    if not user or not chat:
        return
    context.user_data["_audit_user_id"] = user.id
    language = _language(context, user)
    message = update.effective_message
    if update.callback_query:
        kind = "callback"
        parts = (update.callback_query.data or "").split(":")
        action = parts[0] if parts else "unknown"
        content = f"[button: {action}]"
        if len(parts) > 1:
            content += f" {parts[1]}"
        if action == "pick" and len(parts) > 2:
            content += f" result {parts[2]}"
    elif message:
        if message.text is not None:
            kind, content = "text", message.text
        elif message.caption is not None:
            kind, content = "media_caption", message.caption
        elif message.photo:
            kind, content = "photo", "[photo]"
        elif message.document:
            kind = "document"
            content = f"[document: {message.document.file_name or 'unnamed'}]"
        elif message.voice:
            kind, content = "voice", "[voice message]"
        elif message.video:
            kind, content = "video", "[video]"
        elif message.sticker:
            kind, content = "sticker", f"[sticker: {message.sticker.emoji or 'sticker'}]"
        else:
            kind, content = "other", "[non-text message]"
    else:
        return
    record_message(
        context,
        user_id=user.id,
        chat_id=chat.id,
        role="user",
        message_type=kind,
        content=content,
        language=language,
        update_id=update.update_id,
    )


def record_metric(context, event: str, language: str, outcome: str, duration_ms=None, details=None):
    try:
        context.application.bot_data["store"].record_metric(
            event=event,
            language=language,
            outcome=outcome,
            duration_ms=duration_ms,
            details=details,
        )
    except Exception:
        logger.exception("Could not record an operational metric")
