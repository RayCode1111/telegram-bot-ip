# Telegram book-search bot

A Python Telegram bot that searches Z-Library and sends selected PDF results. It runs in webhook mode and is designed for one process.

## Repository layout

- main.py starts the bot.
- book_bot/ contains bot handlers, provider client, rate controls, UI, and SQLite storage.
- Dockerfile and compose.yaml build and run the complete app with Caddy for HTTPS.
- export_conversations.py exports locally stored transcripts.

The repository includes its own small EAPI provider client. Python package dependencies install from requirements.txt; runtime and Docker builds do not need another checkout, bridge, or local package path.

## Search and download behavior

One search per user runs at a time. Duplicate searches get a busy response. Each account can receive up to four successful PDF deliveries in a rolling 24-hour period. Update handling is concurrent across users, while search and download work also has global rate limits. Webhook queue size, provider timeouts, query length, and concurrency are configurable through .env; set `BOT_USER_DOWNLOADS_PER_24_HOURS` to change the per-account download cap.

Search results are ranked and deduplicated using normalized title and author values. The bot stores the selected result in the user's session and sends a PDF after validating the downloaded file. Temporary downloads are removed after delivery or failure.

The bot menu has /start, /search, /language, and /support. Telegram controls the user count shown under a bot's name in search; the bot cannot set that number through the Bot API.

## Local setup

Install Python 3, then run from the repository directory:

    python3 -m venv .venv
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt
    cp .env.example .env
    chmod 600 .env

Set TELEGRAM_BOT_TOKEN, ZLIBRARY_EMAIL, ZLIBRARY_PASSWORD, BOT_WEBHOOK_BASE_URL, and BOT_WEBHOOK_SECRET_TOKEN in .env. For local development, use an HTTPS tunnel such as Cloudflare Quick Tunnel and set BOT_WEBHOOK_BASE_URL to its current hostname. Then run:

    .venv/bin/python main.py

See Deployment.md for repeatable local steps and the full AWS Lightsail Docker deployment.

## Docker and Lightsail

The Docker image is built only from this repository. Compose runs the bot and Caddy; only ports 80 and 443 are public. SQLite and Caddy certificate state are persisted. The bot's port 8080 is private to the Compose network.

Use one Lightsail instance with a stable public IP, a domain A record, and inbound rules for SSH (restricted to your IP), HTTP, and HTTPS. Set secrets in the server's private .env file. See Deployment.md for the commands and update procedure.

## Data, transcripts, and retention

The SQLite database is created at data/bot_analytics.sqlite3 by default. It stores transcripts, user preferences, a registry of distinct accounts that have interacted with the bot, PDF delivery allowance records, and operational metrics. User counts are internal and represent distinct accounts seen by the bot; Telegram's profile/search count is managed by Telegram. Messages and bot replies are stored as text; media binaries are not copied. High-confidence API tokens and password-style key/value strings are redacted. Users and conversations are represented by keyed pseudonymous identifiers; usernames and numeric IDs are not stored.

SQLite is not encrypted at rest. Protect access to the VM and back up its data directory. Transcript entries are pruned after 90 days and metrics after 365 days by default. Set BOT_TRANSCRIPT_RETENTION_DAYS or BOT_METRIC_RETENTION_DAYS to change those periods. Operational metrics do not include search titles or message text.

Before launching, disclose transcript storage in the bot introduction. For example: “Messages and bot replies may be stored locally for service improvement. Please do not send passwords, payment details, or other secrets.”

For read-only access to the database:

    import sqlite3
    db = sqlite3.connect("file:data/bot_analytics.sqlite3?mode=ro", uri=True)
    rows = db.execute(
        "SELECT conversation_key, role, message_type, content, language, created_at "
        "FROM messages ORDER BY conversation_key, created_at, id"
    ).fetchall()

## Transcript exports

Run the exporter with the project's Python:

    .venv/bin/python export_conversations.py
    .venv/bin/python export_conversations.py --format xlsx

Exports are written under exports/ by default and are excluded from Git. Use --output to select a path or --conversation to export one pseudonymous conversation. Treat exports as sensitive and delete them when no longer needed.

## Provider configuration

ZLIBRARY_EMAIL and ZLIBRARY_PASSWORD authenticate provider requests. The client tries its built-in endpoint list; if needed, set ZLIBRARY_EAPI_DOMAIN to a hostname only, without a scheme or path. Provider endpoints can change, so a pinned host may need updating.

## Maintenance mode

Set BOT_MAINTENANCE=true in .env and restart to show the localized maintenance reply. Set it to false to resume searches.
