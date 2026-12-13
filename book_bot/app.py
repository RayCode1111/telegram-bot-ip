"""Telegram application composition root."""

import logging
import os
from asyncio import Queue, Semaphore

from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    TypeHandler,
    filters,
)

from book_bot import config
from book_bot.handlers.audit import capture_update
from book_bot.handlers.callbacks import handle_callback
from book_bot.handlers.commands import (
    language_command,
    set_command_menu,
    start,
    support,
    unknown_command,
)
from book_bot.handlers.search import handle_message, search_command
from book_bot.services.coordinator import SearchCoordinator
from book_bot.storage import NullStore, Store

logger = logging.getLogger(__name__)


async def on_error(update, context) -> None:
    error = context.error
    if error is None:
        logger.error("Unhandled Telegram handler error (unknown)")
    else:
        # Keep user content out of logs, but include the traceback so runtime
        # failures can be diagnosed instead of reporting only the exception type.
        logger.error(
            "Unhandled Telegram handler error (%s)",
            type(error).__name__,
            exc_info=(type(error), error, error.__traceback__),
        )
    try:
        context.application.bot_data["store"].record_metric(
            event="handler_error",
            language="unknown",
            outcome=type(error).__name__ if error else "unknown",
        )
    except Exception:
        logger.exception("Could not record handler error metric")


def build_application() -> Application:
    if not config.BOT_TOKEN:
        raise SystemExit("Missing TELEGRAM_BOT_TOKEN. Add it to .env first.")

    application = (
        Application.builder()
        .token(config.BOT_TOKEN)
        .update_queue(Queue(maxsize=config.MAX_QUEUED_UPDATES))
        .concurrent_updates(config.MAX_CONCURRENT_UPDATES)
        .post_init(set_command_menu)
        .build()
    )
    try:
        application.bot_data["store"] = Store(config.DATABASE_PATH)
    except Exception:
        logger.exception("Transcript database unavailable; continuing without persistence")
        application.bot_data["store"] = NullStore()
    application.bot_data["coordinator"] = SearchCoordinator()
    application.bot_data["download_semaphore"] = Semaphore(config.MAX_CONCURRENT_DOWNLOADS)
    application.bot_data["maintenance"] = config.MAINTENANCE_MODE
    try:
        application.bot_data["store"].record_metric(
            event="bot_start",
            language="unknown",
            outcome="maintenance" if config.MAINTENANCE_MODE else "ready",
        )
    except Exception:
        logger.exception("Could not record startup metric")

    if not (os.getenv("ZLIBRARY_EMAIL") and os.getenv("ZLIBRARY_PASSWORD")):
        logger.warning("ZLIBRARY_EMAIL and ZLIBRARY_PASSWORD are not configured.")

    # Capture every user update before the command/message handler records its reply.
    application.add_handler(TypeHandler(Update, capture_update), group=-1)
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("search", search_command))
    application.add_handler(CommandHandler("language", language_command))
    application.add_handler(CommandHandler("support", support))
    application.add_handler(MessageHandler(filters.COMMAND, unknown_command))
    application.add_handler(CallbackQueryHandler(handle_callback))
    application.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, handle_message))
    application.add_error_handler(on_error)
    return application


def main() -> None:
    logger.info("Book bot is starting.")
    if not config.WEBHOOK_BASE_URL.startswith("https://"):
        raise SystemExit("Set BOT_WEBHOOK_BASE_URL to the public HTTPS origin for this bot.")
    if not config.WEBHOOK_SECRET_TOKEN:
        raise SystemExit("Set BOT_WEBHOOK_SECRET_TOKEN to a private Telegram webhook secret.")
    if not (1 <= len(config.WEBHOOK_SECRET_TOKEN) <= 256) or any(
        char not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
        for char in config.WEBHOOK_SECRET_TOKEN
    ):
        raise SystemExit("BOT_WEBHOOK_SECRET_TOKEN must be 1–256 letters, digits, '_' or '-'.")
    build_application().run_webhook(
        listen=config.WEBHOOK_LISTEN,
        port=config.WEBHOOK_PORT,
        url_path=config.WEBHOOK_PATH,
        webhook_url=config.WEBHOOK_URL,
        secret_token=config.WEBHOOK_SECRET_TOKEN,
        max_connections=config.WEBHOOK_MAX_CONNECTIONS,
        allowed_updates=Update.ALL_TYPES,
    )
