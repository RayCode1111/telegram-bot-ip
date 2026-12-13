"""Shared handler helpers."""

import logging

from book_bot import localization
from book_bot.messaging import reply_text
from book_bot.transcripts import record_metric

logger = logging.getLogger(__name__)


def language(context, user=None) -> str:
    store = context.application.bot_data["store"]
    return localization.language_for(
        context.user_data,
        getattr(user, "id", None),
        store,
        getattr(user, "language_code", None),
    )


async def maintenance_reply(update, context, lang: str) -> bool:
    if not context.application.bot_data["maintenance"]:
        return False
    await reply_text(update, context, localization.text(lang, "maintenance"))
    return True


async def busy_reply(update, context, lang: str) -> bool:
    user = update.effective_user
    if not user:
        return False
    coordinator = context.application.bot_data["coordinator"]
    if coordinator.is_active(user.id):
        should_announce = coordinator.should_announce_busy(user.id)
    elif context.user_data.get("download_busy"):
        should_announce = not context.user_data.get("download_busy_notice")
        context.user_data["download_busy_notice"] = True
    else:
        context.user_data.pop("download_busy_notice", None)
        return False
    if should_announce:
        await reply_text(update, context, localization.text(lang, "busy"))
    return True


def metric(context, event: str, lang: str, outcome: str, duration_ms=None, **details) -> None:
    # Operational details must never include a search title or message body.
    record_metric(context, event, lang, outcome, duration_ms, details)
