# Deployment

This repository contains the bot, its Z-Library provider client, and every runtime dependency needed to build and run it. No neighboring checkout or external bridge program is required.

## Run locally

1. Create the virtual environment and install dependencies:

       python3 -m venv .venv
       .venv/bin/python -m pip install --upgrade pip
       .venv/bin/python -m pip install -r requirements.txt
       cp .env.example .env
       chmod 600 .env

2. Set TELEGRAM_BOT_TOKEN, ZLIBRARY_EMAIL, and ZLIBRARY_PASSWORD in .env. Set BOT_WEBHOOK_BASE_URL to a public HTTPS address and BOT_WEBHOOK_SECRET_TOKEN to a private random value. Generate one with:

       python3 -c 'import secrets; print(secrets.token_urlsafe(32))'

3. For local testing, start a temporary HTTPS tunnel to port 8080 in a second terminal:

       cloudflared tunnel --url http://127.0.0.1:8080

   Put its HTTPS hostname in BOT_WEBHOOK_BASE_URL, then run:

       .venv/bin/python main.py

   Keep both processes running. The temporary tunnel hostname changes after restart.

## Deploy on Amazon Lightsail with Docker

This setup uses one Lightsail Linux VM, Docker Compose, and Caddy for HTTPS. SQLite remains on the VM's persistent disk; no separate database service is required.

### 1. Create the Lightsail instance

1. In Lightsail, create a Linux/Unix Ubuntu 24.04 instance. The $7/month 1 GB plan is a reasonable starting size for the bot and Caddy; move to 2 GB if memory pressure or container restarts occur.
2. Attach a static IPv4 address and record it.
3. Register a domain or use a domain you already control. Create an A record for a hostname such as bot.example.com that points to the static IP.
4. In the Lightsail firewall, allow SSH (TCP 22) only from your own IP, and allow HTTP (TCP 80) and HTTPS (TCP 443). Do not open port 8080.

### 2. Install Docker Engine and Compose

Connect to the instance using Lightsail's browser SSH or an SSH client, then install Docker from its official Ubuntu repository:

       sudo apt update
       sudo apt install -y ca-certificates curl
       sudo install -m 0755 -d /etc/apt/keyrings
       sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
       sudo chmod a+r /etc/apt/keyrings/docker.asc
       echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list
       sudo apt update
       sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
       sudo docker run hello-world
       sudo docker compose version

Docker Compose runs as a plugin to Docker Engine. Using sudo for Docker commands avoids granting the login user full control of the host through the Docker socket.

### 3. Copy this repository to the server

Push this repository to a Git host you control, then clone only this repository on the instance. If the repository is private, configure an SSH deploy key or another private checkout method.

       mkdir -p ~/apps
       cd ~/apps
       git clone YOUR_BOT_REPOSITORY_URL zlib-telegram-bot
       cd ~/apps/zlib-telegram-bot
       cp .env.example .env
       chmod 600 .env
       mkdir -p data
       sudo chown 10001:10001 data

The bot builds from this repository alone. The Docker image does not copy .env, database files, exports, tests, or Git history.

### 4. Configure the hostname and secrets

Edit .env and set these values:

       TELEGRAM_BOT_TOKEN=your_botfather_token
       BOT_WEBHOOK_BASE_URL=https://bot.example.com
       BOT_WEBHOOK_SECRET_TOKEN=your_private_random_secret
       BOT_WEBHOOK_LISTEN=0.0.0.0
       PORT=8080
       ZLIBRARY_EMAIL=your_zlibrary_email
       ZLIBRARY_PASSWORD=your_zlibrary_password

Generate the webhook secret on the VM with:

       python3 -c 'import secrets; print(secrets.token_urlsafe(32))'

Replace bot.example.com in Caddyfile with the same hostname. ZLIBRARY_EAPI_DOMAIN is optional; leave it unset to try the built-in domain list, or set a hostname only if you need to pin a known working endpoint. Keep .env private and do not copy secrets into Dockerfile, Compose build arguments, or Git.

### 5. Start the stack

From the repository directory:

       sudo docker compose up -d --build
       sudo docker compose ps
       sudo docker compose logs -f bot caddy

Caddy obtains and renews the HTTPS certificate once DNS points to the Lightsail static IP and ports 80 and 443 are reachable. The app listens only inside the Compose network; Caddy publishes the public web ports. After startup, send /start to the Telegram bot and try a search.

### Persistent data and updates

The Compose file mounts ./data into the bot container, so SQLite data survives container rebuilds and restarts. The Caddy certificate state also uses named Docker volumes. Back up the Lightsail instance or the data directory regularly.

To deploy an update:

       cd ~/apps/zlib-telegram-bot
       git pull
       sudo docker compose up -d --build

### Updating from your local computer

Use this workflow whenever you change the bot code or deployment files locally. The GitHub repository is the source of code for the Lightsail server; the server pulls a pushed commit and rebuilds its containers.

1. Make and review your changes in your local checkout. Keep `.env`, the `data/` directory, and `aws_lightsail/` local; they contain secrets, runtime data, or your private SSH key and must not be committed.
2. From the local repository, stage and commit the intended code and documentation changes, then push them to `master`:

       git status
       git add <files-you-changed>
       git diff --cached
       git commit -m "Describe the change"
       git push origin master

   Do not use `git add .` unless you have reviewed `git status` and confirmed no secret or runtime files are staged.

3. Connect to Lightsail, pull the new commit, and rebuild/restart the services:

       ssh -i aws_lightsail/LightsailDefaultKey-ap-southeast-1.pem ubuntu@47.130.218.211
       cd ~/apps/zlib-telegram-bot
       git pull --ff-only origin master
       sudo docker compose up -d --build
       sudo docker compose ps
       sudo docker compose logs --tail=100 bot caddy

   `--ff-only` stops if the server has local code changes instead of creating an unexpected merge. Compose reuses the existing `.env`, SQLite data, and Caddy certificate volumes while replacing containers as needed.

4. Send `/start` to the Telegram bot and try a search to confirm the update works. Follow logs with `sudo docker compose logs -f bot caddy` if you need to diagnose a problem.

To change server-only settings or credentials, edit `~/apps/zlib-telegram-bot/.env` directly over SSH and run `sudo docker compose up -d`. Never commit or paste `.env` into chat. Code updates do not overwrite this server file.

Useful operations:

       sudo docker compose logs -f bot
       sudo docker compose restart bot
       sudo docker compose down

Do not run a second copy of this bot with the same Telegram token: each startup registers the webhook, and another copy could replace the active webhook.

## Troubleshooting

- If Caddy cannot get a certificate, verify the A record and inbound ports 80 and 443.
- If webhook setup fails, verify BOT_WEBHOOK_BASE_URL starts with https:// and the secret contains only letters, digits, underscores, or hyphens.
- If search fails, check ZLIBRARY_EMAIL, ZLIBRARY_PASSWORD, and the bot logs. You can set ZLIBRARY_EAPI_DOMAIN to a working hostname if the default domain selection fails.
- If SQLite reports permission errors, restore ownership of the host data directory with sudo chown -R 10001:10001 data.
