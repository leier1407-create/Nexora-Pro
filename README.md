# Nexora

Nexora is a Discord moderation bot with a Discord OAuth2-protected Flask dashboard.

## Run locally

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python bot.py
```

The bot and Waitress-hosted dashboard run in one process. The dashboard listens on `0.0.0.0` and uses `SERVER_PORT`, falling back to `PORT`, then `5000`.

## Discord OAuth setup

In the Discord Developer Portal, add the exact public callback URL to OAuth2 Redirects, for example:

```text
https://YOUR-ACTUAL-HOSTNAME/callback
```

Set the same exact URL as `DISCORD_REDIRECT_URI` in your host environment. `YOUR-ACTUAL-HOSTNAME` is a placeholder; replace it with the real public host assigned to your app. Keep `/callback` at the end. For local testing, add `http://localhost:5000/callback` as another redirect and set it as the local `DISCORD_REDIRECT_URI`.

OAuth requests `identify guilds`. The dashboard restricts guild settings endpoints to servers where the signed-in user has Administrator or Manage Server permissions. `/health` is public for host health checks.

## Bot-Hosting.net

- Install dependencies from `requirements.txt`.
- Startup command: `python bot.py`.
- Configure the environment variables listed below in the host panel. Do not commit real secrets or `.env` files.
- Configure the host's public web port to the same port exposed through `PORT` or `SERVER_PORT`.
- Persistent storage is recommended for `DATABASE_PATH`; ephemeral disks may lose the SQLite database on restart/redeploy.

## Environment variables

- `DISCORD_TOKEN` — bot token
- `DISCORD_CLIENT_ID` — Discord application ID
- `DISCORD_CLIENT_SECRET` — OAuth client secret
- `DISCORD_REDIRECT_URI` — exact public callback URL
- `FLASK_SECRET_KEY` — long random secret; set a stable value in the host panel
- `DATABASE_PATH` — SQLite file path, e.g. `warnings.db`
- `SERVER_PORT` — dashboard port (or use host-provided `PORT`)
- `MOD_LOG_CHANNEL_ID` — optional fallback moderation log channel ID

## Dashboard routes

- `/` — dashboard/login landing page
- `/login` and `/callback` — Discord OAuth
- `/logout` — clear session
- `/health` — public health check
- `/api/guilds` — settings for manageable guilds
- `/api/guilds/<guild_id>/settings` — get/update settings for a guild where the user has permission

Enable the Discord Developer Portal privileged intents **Server Members Intent** and **Message Content Intent** if using the related bot features.
