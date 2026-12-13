"""Telegram slash commands and language menu setup."""

import logging

from telegram import BotCommandScopeChat, BotCommandScopeDefault
from telegram.error import TelegramError

from book_bot import localization
from book_bot.handlers.common import busy_reply, language, maintenance_reply, metric
from book_bot.messaging import reply_text

logger = logging.getLogger(__name__)


async def start(update, context) -> None:
    user = update.effective_user
    lang = language(context, user)
    if await maintenance_reply(update, context, lang):
        return
    if await busy_reply(update, context, lang):
        return
    await set_user_command_menu(context, update.effective_chat, lang)
    await reply_text(update, context, localization.text(lang, "start"))


async def support(update, context) -> None:
    user = update.effective_user
    lang = language(context, user)
    if await busy_reply(update, context, lang):
        return
    await reply_text(update, context, localization.text(lang, "support"), parse_mode="HTML")


async def language_command(update, context) -> None:
    user = update.effective_user
    lang = language(context, user)
    if context.args:
        chosen = " ".join(context.args).strip().lower()
        aliases = {"en": "en", "english": "en", "vi": "vi", "vietnamese": "vi", "tiếng việt": "vi"}
        chosen = aliases.get(chosen)
        if not chosen:
            await reply_text(update, context, localization.text(lang, "language_invalid"))
            return
        context.user_data["language"] = chosen
        try:
            context.application.bot_data["store"].set_language(user.id, chosen)
        except Exception:
            logger.exception("Could not persist language preference")
        await set_user_command_menu(context, update.effective_chat, chosen)
        metric(context, "language_change", chosen, "success")
        await reply_text(update, context, localization.text(chosen, "language_changed"))
        return

    await reply_text(
        update,
        context,
        localization.text(
            lang,
            "language_prompt",
            language=localization.text(lang, "language_code"),
        ),
        reply_markup=localization.language_keyboard(lang),
    )


async def unknown_command(update, context) -> None:
    user = update.effective_user
    lang = language(context, user)
    if await busy_reply(update, context, lang):
        return
    if await maintenance_reply(update, context, lang):
        return
    await reply_text(update, context, localization.text(lang, "unknown_command"))


async def set_command_menu(application) -> None:
    bot = application.bot
    for lang in ("en", "vi"):
        try:
            await bot.set_my_commands(
                localization.menu_commands(lang),
                scope=BotCommandScopeDefault(),
                language_code=lang,
            )
        except TelegramError:
            logger.exception("Could not register Telegram command menu for %s", lang)
    await bot.set_my_commands(localization.menu_commands("en"))


async def set_user_command_menu(context, chat, language_code: str) -> None:
    if not chat or chat.type != "private":
        return
    try:
        await context.bot.set_my_commands(
            localization.menu_commands(language_code),
            scope=BotCommandScopeChat(chat_id=chat.id),
        )
    except TelegramError:
        logger.exception("Could not update this user's command menu")
