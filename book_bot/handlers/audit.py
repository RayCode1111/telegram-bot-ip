"""Early update hook for ordered user transcript capture."""

from book_bot.transcripts import record_incoming


async def capture_update(update, context) -> None:
    await record_incoming(update, context)
