"""User-facing English and Vietnamese strings."""

from __future__ import annotations

from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup

MESSAGES = {
    "en": {
        "start": 'Hi! 📚 To find a book, send /search "book title". I’ll look for PDF matches.\n\nUse /language or /support anytime.',
        "ask_title": "What book are you looking for? Send its title here.",
        "usage_search": 'Usage: /search "book title"',
        "progress": "I'm searching the internet and gathering the best matches. Please wait a moment…",
        "no_matches": "I couldn't find close PDF matches for that title. Try another title or spelling.",
        "catalog_heading": "📚 Results for “{query}”",
        "catalog_hint": "Tap a book below to see its cover and download options.",
        "author_missing": "Author not listed",
        "metadata_missing": "Not listed",
        "size_missing": "size unavailable",
        "book_detail": "📖 <b>{index} · {title}</b>\n\n✍️ {author}\n📅 {year}  ·  🌐 {language}\n📄 PDF  ·  {size}",
        "pick_error": "I couldn't open that book card. Please try again.",
        "search_error": "I couldn't reach the book catalog. Please try again later.",
        "busy": "I'm looking this up now. Please wait until this search finishes before starting another.",
        "rate_limit": "You've searched a lot in a short time. Please wait a little before trying again.",
        "service_busy": "The book service is busy right now. Please try again in a moment.",
        "query_too_long": "That title is too long. Please send a shorter title (up to {maximum} characters).",
        "send_text": "Please send the book title as text.",
        "start_first": "Send /search followed by a book title to search.",
        "language_prompt": "Choose your language. Current language: {language}",
        "language_changed": "Language set to English.",
        "language_invalid": "Choose English or Vietnamese: /language en or /language vi.",
        "language_current": "Your current language is English. Choose one below.",
        "language_en": "🇬🇧 English",
        "language_vi": "🇻🇳 Tiếng Việt",
        "maintenance": "🌙 Eep… this little server had a very stressful day at the company, so it's sleepinggg while maintenance is happening. Please try again when it's awake! 💤",
        "support": "📞 Customer Support\n\nIf you need assistance, contact <a href=\"https://t.me/capybara11111111111\">@capybara11111111111</a>.",
        "download_button": "📥 Get PDF",
        "preparing_button": "⏳ Preparing PDF…",
        "sent_button": "✅ PDF sent",
        "back_button": "↩ Back to results",
        "download_done": "PDF sent! Send another book title whenever you're ready.",
        "download_error": "I couldn't send that PDF. Please try another result or contact /support.",
        "telegram_error": "Telegram couldn't deliver that file. Please try again.",
        "pdf_invalid": "The selected result did not download as a valid PDF.",
        "button_expired": "This button is no longer available.",
        "search_expired": "This result is no longer available. Send /start to search again.",
        "pdf_only": "This result isn't a PDF.",
        "download_limit": "You've reached the limit of {maximum} PDF downloads in 24 hours. Please try again later.",
        "download_limit_unavailable": "Downloads are temporarily unavailable because usage limits could not be checked. Please try again later.",
        "already_preparing": "I'm already preparing that PDF…",
        "unknown_command": "I don't know that command. Try /start, /search, /language, or /support.",
        "language_code": "English",
        "menu_start": "Start book search",
        "menu_search": "Search for a book title",
        "menu_language": "Change language",
        "menu_support": "Contact customer support",
    },
    "vi": {
        "start": 'Xin chào! 📚 Để tìm sách, hãy gửi /search "tên sách". Mình sẽ tìm các bản PDF phù hợp nhé.\n\nBạn có thể dùng /language hoặc /support bất cứ lúc nào.',
        "ask_title": "Bạn muốn tìm cuốn sách nào? Gửi tên sách cho mình nhé.",
        "usage_search": 'Cách dùng: /search "tên sách"',
        "progress": "Mình đang lục tung internet để tổng hợp những kết quả phù hợp cho bạn. Chờ mình một chút nhé…",
        "no_matches": "Mình chưa tìm thấy bản PDF nào đủ phù hợp. Bạn thử tên sách hoặc cách viết khác nhé.",
        "catalog_heading": "📚 Kết quả cho “{query}”",
        "catalog_hint": "Chọn một cuốn bên dưới để xem bìa và tải sách.",
        "author_missing": "Chưa có thông tin tác giả",
        "metadata_missing": "Chưa có thông tin",
        "size_missing": "chưa có dung lượng",
        "book_detail": "📖 <b>{index} · {title}</b>\n\n✍️ {author}\n📅 {year}  ·  🌐 {language}\n📄 PDF  ·  {size}",
        "pick_error": "Mình chưa mở được thông tin sách. Bạn thử lại nhé.",
        "search_error": "Mình chưa kết nối được danh mục sách. Bạn thử lại sau nhé.",
        "busy": "Mình đang tìm sách cho bạn. Bạn chờ mình tìm xong rồi hãy gửi yêu cầu tiếp nhé.",
        "rate_limit": "Bạn vừa tìm sách khá nhanh. Chờ một chút rồi thử lại nhé.",
        "service_busy": "Hiện có nhiều người đang tìm sách. Bạn thử lại sau một chút nhé.",
        "query_too_long": "Tên sách dài quá rồi. Bạn gửi tên ngắn hơn nhé (tối đa {maximum} ký tự).",
        "send_text": "Bạn gửi tên sách bằng tin nhắn văn bản nhé.",
        "start_first": "Gửi /search kèm tên sách để bắt đầu tìm nhé.",
        "language_prompt": "Chọn ngôn ngữ. Ngôn ngữ hiện tại: {language}",
        "language_changed": "Đã chuyển sang tiếng Việt.",
        "language_invalid": "Hãy chọn English hoặc Vietnamese: /language en hoặc /language vi.",
        "language_current": "Ngôn ngữ hiện tại là tiếng Việt. Chọn ngôn ngữ bên dưới nhé.",
        "language_en": "🇬🇧 English",
        "language_vi": "🇻🇳 Tiếng Việt",
        "maintenance": "🌙 Eep… chiếc máy chủ nhỏ này vừa trải qua một ngày căng thẳng ở công ty nên đang ngủ khò khò trong lúc bảo trì. Khi nào máy chủ thức dậy, bạn quay lại nhé! 💤",
        "support": "📞 Hỗ trợ khách hàng\n\nNếu bạn cần hỗ trợ, hãy liên hệ <a href=\"https://t.me/capybara11111111111\">@capybara11111111111</a>.",
        "download_button": "📥 Tải PDF",
        "preparing_button": "⏳ Đang chuẩn bị PDF…",
        "sent_button": "✅ Đã gửi PDF",
        "back_button": "↩ Quay lại kết quả",
        "download_done": "Mình đã gửi PDF rồi nhé! Khi nào sẵn sàng, bạn gửi tên sách tiếp theo.",
        "download_error": "Mình chưa gửi được PDF này. Bạn thử kết quả khác hoặc liên hệ /support nhé.",
        "telegram_error": "Telegram chưa gửi được tệp. Bạn thử lại nhé.",
        "pdf_invalid": "Tệp tải về không phải PDF hợp lệ.",
        "button_expired": "Nút này không còn hiệu lực.",
        "search_expired": "Kết quả này không còn hiệu lực. Gửi /start để tìm lại nhé.",
        "pdf_only": "Kết quả này không phải PDF.",
        "download_limit": "Bạn đã đạt giới hạn {maximum} lượt tải PDF trong 24 giờ. Vui lòng thử lại sau.",
        "download_limit_unavailable": "Tạm thời chưa thể tải vì không kiểm tra được giới hạn sử dụng. Bạn vui lòng thử lại sau nhé.",
        "already_preparing": "Mình đang chuẩn bị PDF này rồi…",
        "unknown_command": "Mình chưa biết lệnh này. Bạn thử /start, /search, /language hoặc /support nhé.",
        "language_code": "Tiếng Việt",
        "menu_start": "Bắt đầu tìm sách",
        "menu_search": "Tìm theo tên sách",
        "menu_language": "Đổi ngôn ngữ",
        "menu_support": "Liên hệ hỗ trợ",
    },
}


def language_for(user_data: dict, user_id: int | None = None, store=None, telegram_code: str | None = None) -> str:
    language = user_data.get("language")
    if language in MESSAGES:
        return language
    if user_id is not None and store is not None:
        try:
            language = store.get_language(user_id)
        except Exception:
            language = None
        if language in MESSAGES:
            user_data["language"] = language
            return language
    language = "vi" if (telegram_code or "").lower().startswith("vi") else "en"
    user_data["language"] = language
    if user_id is not None and store is not None:
        try:
            store.set_language(user_id, language)
        except Exception:
            pass
    return language


def text(lang: str, key: str, **values) -> str:
    # Keep the parameter name distinct from template fields such as
    # ``language=book['language']`` used by the book detail card.
    return MESSAGES.get(lang, MESSAGES["en"])[key].format(**values)


def language_keyboard(language: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(MESSAGES[language]["language_en"], callback_data="language:en"),
            InlineKeyboardButton(MESSAGES[language]["language_vi"], callback_data="language:vi"),
        ]]
    )


def menu_commands(language: str) -> list[BotCommand]:
    messages = MESSAGES[language]
    return [
        BotCommand("start", messages["menu_start"]),
        BotCommand("search", messages["menu_search"]),
        BotCommand("language", messages["menu_language"]),
        BotCommand("support", messages["menu_support"]),
    ]
