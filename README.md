# Nexora

Nexora is a Discord moderation bot with a lightweight Flask dashboard for managing guild settings and moderation events.

## Features
- Slash commands for timeout, kick, ban, warn, and warning management
- Auto-moderation for links and spam
- Guild settings stored in SQLite
- Dashboard endpoints to view and update settings
- Works with Bot-Hosting.net environment variables

## Requirements
- Python 3.10+
- Discord bot token
- Optional: PostgreSQL/SQLite storage adapter not required; SQLite is used by default

## Setup
1. Create a virtual environment
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   ```
2. Install dependencies
   ```bash
   pip install -r requirements.txt
   ```
3. Copy environment variables
   ```bash
   cp .env.example .env
   ```
4. Fill in the values in `.env`
5. Start the bot
   ```bash
   python bot.py
   ```

## Environment variables
- `DISCORD_TOKEN`: bot token
- `DISCORD_CLIENT_ID`: Discord app ID
- `DISCORD_CLIENT_SECRET`: Discord OAuth client secret
- `DISCORD_REDIRECT_URI`: redirect callback URL
- `FLASK_SECRET_KEY`: Flask session secret
- `DATABASE_PATH`: SQLite database path
- `SERVER_PORT`: dashboard port
- `MOD_LOG_CHANNEL_ID`: fallback moderation log channel ID

## Dashboard
The Flask dashboard is started automatically together with the bot and exposes a simple overview page.

- `/` – dashboard overview
- `/health` – health check
- `/api/guilds` – list configured guild settings
- `/api/guilds/<guild_id>/settings` – get or update guild configuration

## Bot commands
- `/timeout`
- `/kick`
- `/ban`
- `/warn`
- `/warnungen`
- `/warnung_loeschen`

## Notes
This project is intentionally built with a straightforward SQLite backend so it runs easily in many hosting environments, including Bot-Hosting.net.
