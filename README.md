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

Set the same exact URL as `DISCORD_REDIRECT_URI` in your host environment. Replace the placeholder with your actual public host and keep `/callback` at the end. For local testing, add `http://localhost:5000/callback` as another redirect and use it as the local `DISCORD_REDIRECT_URI`.

OAuth requests `identify guilds`. The dashboard restricts settings to servers where the signed-in user has Administrator or Manage Server permissions. `/health` and `/api/auth-status` are public; the latter reports safe session/configuration diagnostics, never secrets or access tokens.

## Bot-Hosting.net

- Startup command: `python bot.py`.
- Install dependencies from `requirements.txt`.
- Set `FLASK_SECRET_KEY` to a long, stable random value in the host panel. Do not rotate it on every start.
- Set the public web port to the same value as `PORT` or `SERVER_PORT`.
- Persistent storage is recommended for the SQLite database and `SESSION_FILE_DIR` (defaults to `.flask_session`).
- Ensure the host deploys the intended repository and branch.

## Environment variables

- `DISCORD_TOKEN` — bot token
- `DISCORD_CLIENT_ID` — Discord application ID
- `DISCORD_CLIENT_SECRET` — OAuth client secret
- `DISCORD_REDIRECT_URI` — exact public callback URL
- `FLASK_SECRET_KEY` — stable random session-signing secret
- `SESSION_FILE_DIR` — optional path for server-side login sessions
- `DATABASE_PATH` — SQLite file path, e.g. `warnings.db`
- `SERVER_PORT` — dashboard port (or use host-provided `PORT`)
- `MOD_LOG_CHANNEL_ID` — optional fallback moderation log channel ID

## Dashboard routes

- `/` — dashboard, login status diagnostics, and guild settings UI
- `/login` and `/callback` — Discord OAuth
- `/logout` — clear session
- `/health` — public health check
- `/api/auth-status` — safe authentication/session diagnostics
- `/api/guilds` — manageable servers
- `/api/guilds/<guild_id>/settings` — get/update settings if permitted

Enable the Discord Developer Portal privileged intents **Server Members Intent** and **Message Content Intent** if using related bot features.
