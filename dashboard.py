import json
import os
import secrets
import sqlite3
from functools import wraps
from pathlib import Path
from urllib.parse import urlencode

import requests
from dotenv import load_dotenv
from flask import Flask, abort, jsonify, redirect, render_template_string, request, session, url_for
from flask_session import Session

load_dotenv()

DATABASE_PATH = os.getenv("DATABASE_PATH", "warnings.db")
CLIENT_ID = os.getenv("DISCORD_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("DISCORD_CLIENT_SECRET", "")
BOT_TOKEN = os.getenv("DISCORD_TOKEN", "")
REDIRECT_URI = os.getenv("DISCORD_REDIRECT_URI", "http://localhost:5000/callback")
DISCORD_API = "https://discord.com/api/v10"
SESSION_DIR = os.getenv("SESSION_FILE_DIR", ".flask_session")
SECRET_KEY = os.getenv("FLASK_SECRET_KEY")

DEFAULT_CONFIG = {
    "mod_log_channel_id": "",
    "welcome_channel_id": "",
    "leave_channel_id": "",
    "welcome_message": "Willkommen {user} auf {server}!",
    "leave_message": "{user} hat den Server verlassen.",
    "links_enabled": 0,
    "spam_enabled": 0,
    "spam_limit": 5,
    "spam_window_seconds": 8,
    "raid_enabled": 0,
    "raid_join_count": 8,
    "raid_window_seconds": 30,
    "honeypot_channel_id": "",
    "autorole_id": "",
    "captcha_enabled": 0,
    "captcha_channel_id": "",
    "reaction_roles": "{}",
    "afk_channel_id": "",
    "voice_xp_enabled": 0,
    "voice_xp_per_minute": 1,
    "voice_role_id": "",
    "suggestion_channel_id": "",
    "application_channel_id": "",
    "giveaway_channel_id": "",
    "feedback_channel_id": "",
    "stats_channel_id": "",
    "ticket_category_id": "",
    "support_ping_role_id": "",
    "support_hours": "",
    "team_roles": "[]",
    "backup_channel_id": "",
    "backup_interval_hours": 24,
    "backup_enabled": 0,
    "team_history_channel_id": "",
    "team_role_changes_enabled": 0,
    "verification_role_id": "",
    "verification_message": "Bitte verifiziere dich, um Zugang zu erhalten.",
    "tickets_enabled": 1,
    "ticket_support_role_id": "",
}

LEGACY_KEYS = {
    "mod_log_channel_id",
    "welcome_channel_id",
    "leave_channel_id",
    "welcome_message",
    "leave_message",
    "links_enabled",
    "spam_enabled",
    "spam_limit",
    "spam_window_seconds",
}

BOOL_FIELDS = {
    "links_enabled",
    "spam_enabled",
    "raid_enabled",
    "captcha_enabled",
    "voice_xp_enabled",
    "backup_enabled",
    "team_role_changes_enabled",
    "tickets_enabled",
}

INT_FIELDS = {
    "spam_limit": (2, 20),
    "spam_window_seconds": (1, 120),
    "raid_join_count": (2, 30),
    "raid_window_seconds": (5, 300),
    "voice_xp_per_minute": (1, 30),
    "backup_interval_hours": (1, 168),
}

CHANNEL_FIELDS = {
    "mod_log_channel_id",
    "welcome_channel_id",
    "leave_channel_id",
    "honeypot_channel_id",
    "captcha_channel_id",
    "afk_channel_id",
    "suggestion_channel_id",
    "application_channel_id",
    "giveaway_channel_id",
    "feedback_channel_id",
    "stats_channel_id",
    "backup_channel_id",
    "team_history_channel_id",
}

FIELD_GROUPS = [
    {
        "id": "welcome",
        "title": "Welcome & Logs",
        "description": "Greeting messages and moderation events.",
        "icon": "✦",
        "fields": [
            ("mod_log_channel_id", "Moderation log channel", "channel"),
            ("welcome_channel_id", "Welcome channel", "channel"),
            ("leave_channel_id", "Leave channel", "channel"),
            ("welcome_message", "Welcome message", "textarea"),
            ("leave_message", "Leave message", "textarea"),
        ],
    },
    {
        "id": "moderation",
        "title": "Auto Moderation",
        "description": "Link filters, spam controls, and raid detections.",
        "icon": "⛨",
        "fields": [
            ("links_enabled", "Link filter", "toggle"),
            ("spam_enabled", "Spam filter", "toggle"),
            ("spam_limit", "Spam limit", "number"),
            ("spam_window_seconds", "Spam window (sec)", "number"),
            ("raid_enabled", "Raid detection", "toggle"),
            ("raid_join_count", "Raid join threshold", "number"),
            ("raid_window_seconds", "Raid window (sec)", "number"),
            ("honeypot_channel_id", "Honeypot channel", "channel"),
            ("autorole_id", "Auto role ID", "text"),
            ("team_role_changes_enabled", "Role change logging", "toggle"),
            ("team_history_channel_id", "Role log channel", "channel"),
        ],
    },
    {
        "id": "tickets",
        "title": "Tickets & Support",
        "description": "Community help and issue workflows.",
        "icon": "▤",
        "fields": [
            ("tickets_enabled", "Tickets enabled", "toggle"),
            ("ticket_category_id", "Ticket category ID", "text"),
            ("ticket_support_role_id", "Support role ID", "text"),
            ("support_ping_role_id", "Support ping role ID", "text"),
            ("support_hours", "Support hours", "textarea"),
            ("suggestion_channel_id", "Suggestion channel", "channel"),
            ("application_channel_id", "Application channel", "channel"),
            ("giveaway_channel_id", "Giveaway channel", "channel"),
            ("feedback_channel_id", "Feedback channel", "channel"),
        ],
    },
    {
        "id": "verification",
        "title": "Verification",
        "description": "Member verification and onboarding controls.",
        "icon": "✓",
        "fields": [
            ("captcha_enabled", "Captcha enabled", "toggle"),
            ("captcha_channel_id", "Captcha channel", "channel"),
            ("verification_role_id", "Verified role ID", "text"),
            ("verification_message", "Verification message", "textarea"),
        ],
    },
    {
        "id": "voice",
        "title": "Voice & XP",
        "description": "Voice roles and activity rewards.",
        "icon": "♫",
        "fields": [
            ("voice_xp_enabled", "Voice XP enabled", "toggle"),
            ("voice_xp_per_minute", "XP per minute", "number"),
            ("voice_role_id", "Voice role ID", "text"),
            ("afk_channel_id", "AFK voice channel", "channel"),
        ],
    },
    {
        "id": "automation",
        "title": "Automation",
        "description": "Backups, reaction roles, and team automation.",
        "icon": "⚙",
        "fields": [
            ("backup_enabled", "Backups enabled", "toggle"),
            ("backup_channel_id", "Backup channel", "channel"),
            ("backup_interval_hours", "Backup interval (hours)", "number"),
            ("stats_channel_id", "Statistics channel", "channel"),
            ("reaction_roles", "Reaction roles JSON", "textarea"),
            ("team_roles", "Team roles JSON", "textarea"),
        ],
    },
]

app = Flask(__name__)
app.secret_key = SECRET_KEY or secrets.token_hex(32)
app.config.update(
    SESSION_TYPE="filesystem",
    SESSION_FILE_DIR=SESSION_DIR,
    SESSION_PERMANENT=True,
    SESSION_USE_SIGNER=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=REDIRECT_URI.startswith("https://"),
    PERMANENT_SESSION_LIFETIME=60 * 60 * 12,
)
Path(SESSION_DIR).mkdir(parents=True, exist_ok=True)
Session(app)


def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_db():
    with get_db_connection() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS guild_settings (
                guild_id TEXT PRIMARY KEY,
                mod_log_channel_id TEXT NOT NULL DEFAULT '',
                welcome_channel_id TEXT NOT NULL DEFAULT '',
                leave_channel_id TEXT NOT NULL DEFAULT '',
                welcome_message TEXT NOT NULL DEFAULT 'Willkommen {user} auf {server}!',
                leave_message TEXT NOT NULL DEFAULT '{user} hat den Server verlassen.',
                links_enabled INTEGER NOT NULL DEFAULT 0,
                spam_enabled INTEGER NOT NULL DEFAULT 0,
                spam_limit INTEGER NOT NULL DEFAULT 5,
                spam_window_seconds INTEGER NOT NULL DEFAULT 8
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS guild_config (
                guild_id TEXT PRIMARY KEY,
                config_json TEXT NOT NULL DEFAULT '{}'
            )"""
        )


ensure_db()


def require_login(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("discord_id"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "not_authenticated", "login_url": url_for("login")}), 401
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def manageable_guild(guild_id):
    if not guild_id.isdecimal():
        abort(400, "Ungültige Server-ID.")
    for guild in session.get("guilds", []):
        if guild.get("id") == guild_id:
            permissions = int(guild.get("permissions", "0"))
            if permissions & (0x8 | 0x20):
                return
    abort(403, "Du brauchst Administrator- oder Server verwalten-Berechtigung.")


def fetch_text_channels(guild_id):
    if not BOT_TOKEN:
        abort(503, "Die Bot-Verbindung ist nicht konfiguriert.")
    try:
        response = requests.get(
            f"{DISCORD_API}/guilds/{guild_id}/channels",
            headers={"Authorization": f"Bot {BOT_TOKEN}"},
            timeout=10,
        )
    except requests.RequestException:
        app.logger.exception("Discord channel request failed")
        abort(502, "Discord-Kanäle konnten gerade nicht geladen werden.")
    if response.status_code == 404:
        abort(404, "Der Bot ist nicht auf diesem Server oder der Server wurde nicht gefunden.")
    if response.status_code in (401, 403):
        app.logger.error("Discord rejected token while fetching guild channels (HTTP %s)", response.status_code)
        abort(502, "Discord hat die Bot-Verbindung abgelehnt. Bitte Bot-Token und Berechtigungen prüfen.")
    if not response.ok:
        app.logger.error("Discord channel request returned HTTP %s", response.status_code)
        abort(502, "Discord-Kanäle konnten gerade nicht geladen werden.")
    return [channel for channel in response.json() if channel.get("type") in (0, 5)]


def bounded_int(value, name, minimum, maximum):
    try:
        result = int(value)
    except (TypeError, ValueError):
        abort(400, f"{name} muss eine Zahl sein.")
    if not minimum <= result <= maximum:
        abort(400, f"{name} muss zwischen {minimum} und {maximum} liegen.")
    return result


def get_config(guild_id):
    config = DEFAULT_CONFIG.copy()
    with get_db_connection() as conn:
        row = conn.execute("SELECT config_json FROM guild_config WHERE guild_id=?", (guild_id,)).fetchone()
        if row:
            try:
                loaded = json.loads(row["config_json"])
                if isinstance(loaded, dict):
                    config.update(loaded)
            except (TypeError, ValueError):
                app.logger.exception("Failed to parse guild config JSON")
        legacy = conn.execute(
            "SELECT * FROM guild_settings WHERE guild_id=?",
            (guild_id,),
        ).fetchone()
        if legacy:
            for key in LEGACY_KEYS:
                if key in legacy.keys() and legacy[key] not in (None, ""):
                    config[key] = legacy[key]
    return config


def parse_payload(payload):
    if not isinstance(payload, dict):
        abort(400, "JSON-Objekt erwartet.")
    result = DEFAULT_CONFIG.copy()
    for key in BOOL_FIELDS:
        try:
            value = int(payload.get(key, result[key]))
        except (TypeError, ValueError):
            abort(400, f"{key} muss 0 oder 1 sein.")
        if value not in (0, 1):
            abort(400, f"{key} muss 0 oder 1 sein.")
        result[key] = value

    for key, (minimum, maximum) in INT_FIELDS.items():
        result[key] = bounded_int(payload.get(key, result[key]), key, minimum, maximum)

    for key, default in DEFAULT_CONFIG.items():
        if key in BOOL_FIELDS or key in INT_FIELDS:
            continue
        value = payload.get(key, default)
        if isinstance(value, (dict, list)):
            result[key] = json.dumps(value, ensure_ascii=False)
        else:
            result[key] = str(value or "")[:2000]
    return result


@app.route("/")
def index():
    return render_template_string(
        DASHBOARD_HTML,
        logged_in=bool(session.get("discord_id")),
        username=session.get("username", ""),
        field_groups=FIELD_GROUPS,
        field_groups_json=json.dumps(FIELD_GROUPS),
    )


@app.route("/health")
def health_check():
    return jsonify({"ok": True})


@app.route("/api/auth-status")
def auth_status():
    return jsonify(
        {
            "authenticated": bool(session.get("discord_id")),
            "username": session.get("username"),
            "oauth_client_configured": bool(CLIENT_ID and CLIENT_SECRET),
            "secure_cookie": app.config["SESSION_COOKIE_SECURE"],
        }
    )


@app.route("/login")
def login():
    if not CLIENT_ID or not CLIENT_SECRET:
        abort(500, "DISCORD_CLIENT_ID und DISCORD_CLIENT_SECRET müssen gesetzt sein.")
    state = secrets.token_urlsafe(32)
    session["oauth_state"] = state
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": "identify guilds",
        "state": state,
    }
    return redirect(f"https://discord.com/oauth2/authorize?{urlencode(params)}")


@app.route("/callback")
def callback():
    if request.args.get("error"):
        return redirect(url_for("index", login_error="discord"))
    code = request.args.get("code")
    state = request.args.get("state", "")
    expected_state = session.pop("oauth_state", "")
    if not code or not expected_state or not secrets.compare_digest(state, expected_state):
        app.logger.warning("OAuth state validation failed")
        return redirect(url_for("index", login_error="state"))
    try:
        token_response = requests.post(
            f"{DISCORD_API}/oauth2/token",
            data={
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": REDIRECT_URI,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=15,
        )
        token_response.raise_for_status()
        access_token = token_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {access_token}"}
        user_response = requests.get(f"{DISCORD_API}/users/@me", headers=headers, timeout=15)
        guild_response = requests.get(f"{DISCORD_API}/users/@me/guilds", headers=headers, timeout=15)
        user_response.raise_for_status()
        guild_response.raise_for_status()
    except (requests.RequestException, KeyError, ValueError):
        app.logger.exception("Discord OAuth token/profile request failed.")
        return redirect(url_for("index", login_error="discord_api"))

    user = user_response.json()
    session.clear()
    session.permanent = True
    session["discord_id"] = user["id"]
    session["username"] = user.get("global_name") or user.get("username", "Discord User")
    session["guilds"] = guild_response.json()
    return redirect(url_for("index", login_success="1"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/api/guilds")
@require_login
def list_guilds():
    permitted_guilds = []
    for guild in session.get("guilds", []):
        permissions = int(guild.get("permissions", "0"))
        if permissions & (0x8 | 0x20):
            permitted_guilds.append(guild)
    guild_ids = [g["id"] for g in permitted_guilds]
    configured = set()
    if guild_ids:
        placeholders = ",".join("?" for _ in guild_ids)
        with get_db_connection() as conn:
            rows = conn.execute(f"SELECT guild_id FROM guild_config WHERE guild_id IN ({placeholders})", guild_ids).fetchall()
        configured = {row["guild_id"] for row in rows}
    return jsonify(
        {"guilds": [{"id": g["id"], "name": g.get("name", "Unnamed Server"), "configured": g["id"] in configured} for g in permitted_guilds]}
    )


@app.route("/api/guilds/<guild_id>/channels")
@require_login
def list_guild_channels(guild_id):
    manageable_guild(guild_id)
    return jsonify(
        {
            "channels": [
                {"id": str(channel["id"]), "name": channel.get("name", "text-channel"), "type": channel["type"]}
                for channel in fetch_text_channels(guild_id)
            ]
        }
    )


@app.route("/api/guilds/<guild_id>/settings", methods=["GET", "POST"])
@require_login
def guild_settings(guild_id):
    manageable_guild(guild_id)
    with get_db_connection() as conn:
        if request.method == "POST":
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                abort(400, "JSON-Objekt erwartet.")
            selected_channel_ids = {str(payload.get(key, "")) for key in CHANNEL_FIELDS if payload.get(key)}
            allowed_channel_ids = {str(channel["id"]) for channel in fetch_text_channels(guild_id)}
            if selected_channel_ids and not selected_channel_ids.issubset(allowed_channel_ids):
                abort(400, "Bitte wähle nur Textkanäle dieses Servers aus.")

            parsed = parse_payload(payload)
            conn.execute(
                """INSERT INTO guild_settings (
                    guild_id,
                    mod_log_channel_id,
                    welcome_channel_id,
                    leave_channel_id,
                    welcome_message,
                    leave_message,
                    links_enabled,
                    spam_enabled,
                    spam_limit,
                    spam_window_seconds
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(guild_id) DO UPDATE SET
                    mod_log_channel_id=excluded.mod_log_channel_id,
                    welcome_channel_id=excluded.welcome_channel_id,
                    leave_channel_id=excluded.leave_channel_id,
                    welcome_message=excluded.welcome_message,
                    leave_message=excluded.leave_message,
                    links_enabled=excluded.links_enabled,
                    spam_enabled=excluded.spam_enabled,
                    spam_limit=excluded.spam_limit,
                    spam_window_seconds=excluded.spam_window_seconds""",
                (
                    guild_id,
                    parsed["mod_log_channel_id"],
                    parsed["welcome_channel_id"],
                    parsed["leave_channel_id"],
                    parsed["welcome_message"],
                    parsed["leave_message"],
                    parsed["links_enabled"],
                    parsed["spam_enabled"],
                    parsed["spam_limit"],
                    parsed["spam_window_seconds"],
                ),
            )
            conn.execute(
                "INSERT INTO guild_config(guild_id, config_json) VALUES(?, ?) ON CONFLICT(guild_id) DO UPDATE SET config_json=excluded.config_json",
                (guild_id, json.dumps(parsed, ensure_ascii=False)),
            )
            conn.commit()
    return jsonify({"settings": get_config(guild_id)})


DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#10131c">
  <title>Nexora | Dashboard</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #10131c;
      --bg-two: #121827;
      --panel: #171d2b;
      --panel-strong: #1b2131;
      --panel-soft: #1e2538;
      --line: rgba(255,255,255,.08);
      --line-strong: rgba(169,149,255,.18);
      --text: #edf0f7;
      --muted: #9aa5bb;
      --muted-two: #7e879c;
      --accent: #9b8cff;
      --accent-strong: #7a69ee;
      --accent-soft: rgba(155,140,255,.15);
      --green: #5ad3a2;
      --green-soft: rgba(90,211,162,.1);
      --yellow: #f3c56c;
      --yellow-soft: rgba(243,197,108,.12);
      --red: #ff858f;
      --red-soft: rgba(255,133,143,.12);
      --shadow: 0 18px 40px rgba(0,0,0,.28);
      --radius: 18px;
    }

    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      min-height: 100vh;
      background:
        radial-gradient(circle at top right, rgba(121,103,255,.18), transparent 30%),
        radial-gradient(circle at top left, rgba(120,90,255,.08), transparent 28%),
        var(--bg);
      color: var(--text);
      font-family: Inter, "Segoe UI", sans-serif;
      line-height: 1.4;
    }
    button, input, select, textarea { font: inherit; }
    a { color: inherit; text-decoration: none; }
    [hidden] { display: none !important; }

    .layout {
      display: grid;
      grid-template-columns: 250px minmax(0,1fr);
      min-height: 100vh;
    }

    .sidebar {
      position: sticky;
      top: 0;
      height: 100vh;
      padding: 20px 16px 18px;
      border-right: 1px solid var(--line);
      background: rgba(14, 18, 28, .88);
      backdrop-filter: blur(12px);
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 10px 8px 18px;
      font-size: 18px;
      font-weight: 800;
      letter-spacing: -.3px;
    }

    .brand-mark {
      width: 34px;
      height: 34px;
      display: grid;
      place-items: center;
      border-radius: 12px;
      background: linear-gradient(145deg, #b39cff, #6252db);
      box-shadow: 0 10px 22px rgba(116,98,232,.38);
      font-size: 16px;
      font-weight: 800;
    }

    .server-pill {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px 12px;
      border: 1px solid var(--line);
      border-radius: 12px;
      background: rgba(255,255,255,.02);
      color: var(--muted);
      font-size: 12px;
      min-height: 48px;
    }

    .server-pill .icon {
      width: 28px;
      height: 28px;
      display: grid;
      place-items: center;
      border-radius: 9px;
      color: #c5bbff;
      background: rgba(160,143,255,.14);
      font-size: 13px;
    }

    .nav-label {
      margin: 8px 10px 8px;
      color: var(--muted-two);
      text-transform: uppercase;
      letter-spacing: 1.2px;
      font-size: 10px;
      font-weight: 800;
    }

    .nav {
      display: grid;
      gap: 4px;
    }

    .nav-btn {
      width: 100%;
      border: 0;
      background: transparent;
      color: #a7b0c5;
      padding: 11px 12px;
      border-radius: 10px;
      text-align: left;
      display: flex;
      align-items: center;
      gap: 10px;
      cursor: pointer;
      transition: background .17s ease, color .17s ease;
      font-size: 12px;
      font-weight: 600;
    }

    .nav-btn:hover, .nav-btn.active {
      background: linear-gradient(90deg, rgba(155,140,255,.16), rgba(155,140,255,.06));
      color: var(--text);
    }

    .nav-icon {
      width: 18px;
      display: inline-block;
      text-align: center;
      color: #b9adff;
    }

    .sidebar-footer {
      margin-top: auto;
      padding: 12px 14px;
      border: 1px solid var(--line);
      border-radius: 14px;
      background: linear-gradient(145deg, rgba(33,33,53,.9), rgba(20,23,35,.95));
      color: var(--muted);
      font-size: 11px;
      line-height: 1.5;
    }

    .sidebar-footer strong {
      color: var(--text);
      display: block;
      margin-bottom: 4px;
    }

    .main {
      min-width: 0;
      padding: 0 34px 42px;
    }

    .topbar {
      height: 70px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      border-bottom: 1px solid var(--line);
      gap: 16px;
    }

    .breadcrumb {
      color: var(--muted);
      font-size: 12px;
    }

    .breadcrumb strong {
      color: var(--text);
      font-weight: 600;
    }

    .top-actions {
      display: flex;
      align-items: center;
      gap: 14px;
    }

    .live-pill {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 7px 10px;
      border: 1px solid var(--line);
      border-radius: 999px;
      background: rgba(255,255,255,.02);
      color: #d3d9e7;
      font-size: 11px;
    }

    .live-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--green);
      box-shadow: 0 0 12px rgba(90,211,162,.8);
    }

    .user-avatar {
      width: 32px;
      height: 32px;
      display: grid;
      place-items: center;
      border-radius: 50%;
      background: linear-gradient(145deg, #a796ff, #5d51d1);
      font-weight: 800;
      font-size: 12px;
    }

    .content {
      max-width: 1220px;
      margin: 0 auto;
    }

    .page-head {
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      gap: 16px;
      padding: 28px 0 18px;
    }

    .eyebrow {
      color: var(--accent);
      text-transform: uppercase;
      letter-spacing: 1.6px;
      font-size: 10px;
      font-weight: 800;
    }

    h1 {
      margin: 8px 0 5px;
      font-size: 28px;
      letter-spacing: -.8px;
    }

    .subtitle {
      margin: 0;
      color: var(--muted);
      font-size: 12px;
    }

    .button {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 38px;
      padding: 0 16px;
      border-radius: 10px;
      border: 1px solid transparent;
      cursor: pointer;
      background: linear-gradient(135deg, #9b8cff, #7060e6);
      color: white;
      font-weight: 700;
      font-size: 12px;
      box-shadow: 0 10px 22px rgba(122,105,238,.2);
      transition: transform .15s ease, filter .15s ease;
    }

    .button:hover { transform: translateY(-1px); filter: brightness(1.08); }
    .button.secondary {
      background: rgba(255,255,255,.04);
      border-color: var(--line);
      color: var(--text);
      box-shadow: none;
    }

    .stats-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }

    .stat-card {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 14px 16px;
      border: 1px solid var(--line);
      border-radius: var(--radius);
      background: linear-gradient(140deg, var(--panel-strong), var(--panel));
      box-shadow: var(--shadow);
    }

    .stat-icon {
      width: 34px;
      height: 34px;
      display: grid;
      place-items: center;
      border-radius: 10px;
      background: rgba(160,143,255,.12);
      color: #b9adff;
      font-size: 15px;
    }

    .stat-label {
      color: var(--muted);
      font-size: 10px;
      text-transform: uppercase;
      letter-spacing: .12em;
    }

    .stat-value {
      margin-top: 4px;
      font-size: 16px;
      font-weight: 800;
      letter-spacing: -.3px;
    }

    .workspace {
      display: grid;
      grid-template-columns: minmax(0,1fr) 300px;
      gap: 16px;
      align-items: start;
    }

    .panel {
      padding: 18px;
      border: 1px solid var(--line);
      border-radius: var(--radius);
      background: linear-gradient(145deg, rgba(26,31,42,.92), rgba(19,23,33,.96));
      box-shadow: var(--shadow);
    }

    .panel-head {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 15px;
      margin-bottom: 14px;
    }

    .panel-title {
      margin: 0;
      font-size: 15px;
      letter-spacing: -.2px;
    }

    .panel-desc {
      margin: 6px 0 0;
      color: var(--muted);
      font-size: 11px;
      line-height: 1.5;
    }

    .guild-select {
      width: min(260px, 46%);
    }

    select, input, textarea {
      width: 100%;
      min-height: 38px;
      padding: 9px 10px;
      border: 1px solid rgba(255,255,255,.1);
      border-radius: 10px;
      background: #111827;
      color: var(--text);
      outline: none;
      font-size: 12px;
    }

    textarea {
      min-height: 76px;
      resize: vertical;
      line-height: 1.45;
    }

    select:focus, input:focus, textarea:focus {
      border-color: rgba(155,140,255,.7);
      box-shadow: 0 0 0 4px rgba(155,140,255,.1);
    }

    .page-message {
      margin: 0 0 14px;
      color: var(--muted);
      font-size: 11px;
      min-height: 18px;
    }

    .overview-view {
      display: block;
    }

    .module-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }

    .module-card {
      padding: 14px 14px 12px;
      border: 1px solid var(--line);
      border-radius: 14px;
      background: linear-gradient(145deg, rgba(28,35,49,.9), rgba(18,23,35,.9));
      color: var(--text);
      text-align: left;
      cursor: pointer;
      transition: transform .14s ease, border-color .14s ease, background .14s ease;
    }

    .module-card:hover {
      transform: translateY(-2px);
      border-color: rgba(155,140,255,.45);
      background: linear-gradient(145deg, rgba(37,46,65,.92), rgba(21,26,37,.9));
    }

    .module-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .module-icon {
      width: 32px;
      height: 32px;
      border-radius: 10px;
      display: grid;
      place-items: center;
      background: rgba(160,143,255,.12);
      color: #b8aaff;
      font-size: 15px;
    }

    .module-arrow {
      color: var(--muted-two);
      font-size: 12px;
    }

    .module-card strong {
      display: block;
      margin-top: 12px;
      font-size: 13px;
      font-weight: 700;
    }

    .module-card small {
      display: block;
      margin-top: 5px;
      color: var(--muted);
      font-size: 10px;
      line-height: 1.5;
    }

    .settings-view {
      display: none;
    }

    .settings-view.active {
      display: block;
    }

    .back-button {
      border: 0;
      background: transparent;
      color: #beb5ff;
      font-size: 11px;
      padding: 0 0 12px;
      cursor: pointer;
    }

    .module-settings {
      display: none;
    }

    .module-settings.active {
      display: block;
    }

    .fields {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }

    .field.full {
      grid-column: 1 / -1;
    }

    label {
      display: block;
      margin-bottom: 6px;
      color: #d1d7e8;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: .06em;
      text-transform: uppercase;
    }

    .save-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      margin-top: 16px;
      padding-top: 14px;
      border-top: 1px solid var(--line);
    }

    #save-message {
      color: var(--muted);
      font-size: 10px;
      min-height: 12px;
    }

    .status-list {
      display: grid;
      gap: 0;
    }

    .status-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 10px 0;
      border-bottom: 1px solid var(--line);
      font-size: 11px;
      color: var(--muted);
    }

    .status-row:last-child {
      border-bottom: 0;
      padding-bottom: 0;
    }

    .status-value {
      display: flex;
      align-items: center;
      gap: 7px;
      color: var(--text);
    }

    .status-bullet {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--green);
      display: inline-block;
    }

    .status-bullet.warn { background: var(--yellow); }
    .status-bullet.bad { background: var(--red); }

    .side-stack {
      display: grid;
      gap: 16px;
    }

    .help-list {
      display: grid;
      gap: 12px;
    }

    .help-item {
      display: flex;
      gap: 10px;
      align-items: flex-start;
    }

    .help-index {
      width: 22px;
      height: 22px;
      display: grid;
      place-items: center;
      border-radius: 8px;
      background: rgba(160,143,255,.12);
      color: #b8aaff;
      font-size: 9px;
      font-weight: 800;
    }

    .help-item strong {
      display: block;
      font-size: 11px;
      margin-bottom: 3px;
    }

    .help-item span {
      display: block;
      color: var(--muted);
      font-size: 10px;
      line-height: 1.5;
    }

    .toast {
      position: fixed;
      right: 22px;
      bottom: 22px;
      max-width: min(380px, calc(100vw - 32px));
      padding: 12px 14px;
      border: 1px solid var(--line);
      border-radius: 11px;
      background: #1d2435;
      color: var(--text);
      font-size: 11px;
      box-shadow: var(--shadow);
      opacity: 0;
      transform: translateY(8px);
      transition: opacity .2s ease, transform .2s ease;
      pointer-events: none;
    }

    .toast.show {
      opacity: 1;
      transform: translateY(0);
    }

    @media (max-width: 980px) {
      .layout { grid-template-columns: 1fr; }
      .sidebar {
        position: static;
        height: auto;
        border-right: none;
        border-bottom: 1px solid var(--line);
        padding-bottom: 12px;
      }
      .sidebar-footer { display: none; }
      .workspace { grid-template-columns: 1fr; }
      .stats-grid { grid-template-columns: repeat(2, minmax(0,1fr)); }
    }

    @media (max-width: 620px) {
      .main { padding: 0 18px 28px; }
      .page-head { flex-direction: column; align-items: flex-start; }
      .stats-grid, .module-grid, .fields { grid-template-columns: 1fr; }
      .guild-select { width: 100%; }
      .panel-head { flex-direction: column; }
      .save-row { flex-direction: column; align-items: flex-start; }
    }
  </style>
</head>
<body>
  <div class="layout">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">N</div>
        <span>Nexora</span>
      </div>

      <div class="server-pill">
        <div class="icon">▦</div>
        <div id="sidebar-server">Select a server</div>
      </div>

      <div class="nav-label">Workspace</div>
      <nav class="nav" aria-label="Dashboard navigation">
        <button class="nav-btn active" type="button" data-view="overview">
          <span class="nav-icon">◫</span>
          Overview
        </button>
        <button class="nav-btn" type="button" data-view="modules">
          <span class="nav-icon">▦</span>
          Modules
        </button>
        <button class="nav-btn" type="button" data-view="system">
          <span class="nav-icon">⚙</span>
          System status
        </button>
      </nav>

      <div class="sidebar-footer">
        <strong>Nexora Control Center</strong>
        Server tools, module settings, and status checks in one place.
      </div>
    </aside>

    <main class="main">
      <header class="topbar">
        <div class="breadcrumb">Workspace <span aria-hidden="true">/</span> <strong id="crumb-title">Overview</strong></div>
        <div class="top-actions">
          <div class="live-pill"><span class="live-dot"></span><span id="top-status">Checking connection</span></div>
          {% if logged_in %}
            <div class="user-avatar" title="{{ username }}">{{ username[:1]|upper }}</div>
          {% endif %}
        </div>
      </header>

      <div class="content">
        <section class="page-head">
          <div>
            <div class="eyebrow">Nexora Control Center</div>
            <h1 id="page-title">Dashboard</h1>
            <p class="subtitle">Powerful community tools in one clean dashboard.</p>
          </div>
          {% if logged_in %}
            <a class="button secondary" href="{{ url_for('logout') }}">Log out</a>
          {% else %}
            <a class="button" href="{{ url_for('login') }}">Login with Discord</a>
          {% endif %}
        </section>

        <section class="stats-grid" aria-label="Overview statistics">
          <div class="stat-card">
            <div class="stat-icon">⌁</div>
            <div>
              <div class="stat-label">Discord</div>
              <div id="stat-oauth" class="stat-value">Checking…</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon">◉</div>
            <div>
              <div class="stat-label">Session</div>
              <div id="stat-session" class="stat-value">Checking…</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon">♧</div>
            <div>
              <div class="stat-label">Servers</div>
              <div id="stat-guild-count" class="stat-value">—</div>
            </div>
          </div>
        </section>

        <div class="workspace">
          <section class="panel">
            <div class="panel-head">
              <div>
                <h2 id="module-heading" class="panel-title">Server modules</h2>
                <p id="module-description" class="panel-desc">Choose a server and open a module to configure it.</p>
              </div>
              <div class="guild-select">
                <select id="guild" aria-label="Choose server">
                  <option value="">Loading servers…</option>
                </select>
              </div>
            </div>

            <p id="guild-message" class="page-message">{% if logged_in %}Choose a server you can manage.{% else %}Sign in with Discord to configure a server.{% endif %}</p>

            <div id="overview-view" class="overview-view">
              <div class="module-grid">
                {% for group in field_groups %}
                  <button class="module-card" type="button" data-module="{{ group['id'] }}">
                    <div class="module-top">
                      <div class="module-icon">{{ group['icon'] }}</div>
                      <div class="module-arrow">↗</div>
                    </div>
                    <strong>{{ group['title'] }}</strong>
                    <small>{{ group['description'] }}</small>
                  </button>
                {% endfor %}
              </div>
            </div>

            <div id="settings-view" class="settings-view">
              <button id="back-button" class="back-button" type="button">← Back to modules</button>

              <form id="guild-settings" hidden>
                {% for group in field_groups %}
                  <div class="module-settings" data-module-id="{{ group['id'] }}" hidden>
                    <div class="fields">
                      {% for key, label, kind in group['fields'] %}
                        <div class="field {% if kind == 'textarea' %}full{% endif %}">
                          <label for="{{ key }}">{{ label }}</label>
                          {% if kind == 'channel' %}
                            <select id="{{ key }}" name="{{ key }}">
                              <option value="">Not set</option>
                            </select>
                          {% elif kind == 'toggle' %}
                            <select id="{{ key }}" name="{{ key }}">
                              <option value="0">Disabled</option>
                              <option value="1">Enabled</option>
                            </select>
                          {% elif kind == 'textarea' %}
                            <textarea id="{{ key }}" name="{{ key }}"></textarea>
                          {% elif kind == 'number' %}
                            <input id="{{ key }}" name="{{ key }}" type="number">
                          {% else %}
                            <input id="{{ key }}" name="{{ key }}" type="text">
                          {% endif %}
                        </div>
                      {% endfor %}
                    </div>

                    <div class="save-row">
                      <span id="save-message" role="status">Changes are applied after saving.</span>
                      <button class="button" type="submit">Save settings</button>
                    </div>
                  </div>
                {% endfor %}
              </form>
            </div>
          </section>

          <aside class="side-stack">
            <section class="panel" id="system-panel">
              <div class="panel-head">
                <div>
                  <h2 class="panel-title">System status</h2>
                  <p class="panel-desc">Connection and setup overview.</p>
                </div>
              </div>

              <div class="status-list">
                <div class="status-row">
                  <span>Discord OAuth</span>
                  <span class="status-value"><i class="status-bullet" id="oauth-bullet"></i><span id="oauth-detail">Checking</span></span>
                </div>
                <div class="status-row">
                  <span>Dashboard session</span>
                  <span class="status-value"><i class="status-bullet warn" id="session-bullet"></i><span id="session-detail">Checking</span></span>
                </div>
                <div class="status-row">
                  <span>Server config</span>
                  <span class="status-value"><i class="status-bullet warn" id="guild-bullet"></i><span id="guild-detail">Waiting</span></span>
                </div>
              </div>
            </section>

            <section class="panel">
              <div class="panel-head">
                <div>
                  <h2 class="panel-title">Quick setup</h2>
                  <p class="panel-desc">Three steps to get started.</p>
                </div>
              </div>

              <div class="help-list">
                <div class="help-item">
                  <div class="help-index">01</div>
                  <div>
                    <strong>Select your server</strong>
                    <span>Choose the Discord server you manage.</span>
                  </div>
                </div>
                <div class="help-item">
                  <div class="help-index">02</div>
                  <div>
                    <strong>Open a module</strong>
                    <span>Adjust welcome, moderation, tickets, or automation settings.</span>
                  </div>
                </div>
                <div class="help-item">
                  <div class="help-index">03</div>
                  <div>
                    <strong>Save changes</strong>
                    <span>Everything syncs from the shared database.</span>
                  </div>
                </div>
              </div>
            </section>
          </aside>
        </div>
      </div>
    </main>
  </div>

  <div id="toast" class="toast" role="status" aria-live="polite"></div>

  <script>
    const FIELD_GROUPS = {{ field_groups_json|safe }};
    const toastNode = document.getElementById('toast');
    let toastTimer = null;

    function showToast(message) {
      toastNode.textContent = message;
      toastNode.classList.add('show');
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => toastNode.classList.remove('show'), 3000);
    }

    function setStatus(textId, bulletId, text, state = 'ok') {
      const textEl = document.getElementById(textId);
      const bulletEl = document.getElementById(bulletId);
      textEl.textContent = text;
      bulletEl.className = 'status-bullet' + (state === 'ok' ? '' : ` ${state}`);
    }

    async function fetchJson(url, options = {}) {
      const response = await fetch(url, options);
      let data = {};
      try { data = await response.json(); } catch (_) {}
      if (!response.ok) throw new Error(data.error || data.message || `HTTP ${response.status}`);
      return data;
    }

    function showOverview() {
      document.getElementById('overview-view').style.display = 'block';
      document.getElementById('settings-view').classList.remove('active');
      document.querySelectorAll('.module-settings').forEach(block => block.hidden = true);
      document.getElementById('module-heading').textContent = 'Server modules';
      document.getElementById('module-description').textContent = 'Choose a server and open a module to configure it.';
      document.getElementById('page-title').textContent = 'Dashboard';
      document.getElementById('crumb-title').textContent = 'Overview';
    }

    function showModule(moduleId) {
      document.getElementById('overview-view').style.display = 'none';
      document.getElementById('settings-view').classList.add('active');
      const form = document.getElementById('guild-settings');
      form.hidden = false;
      document.querySelectorAll('.module-settings').forEach(block => {
        const isActive = block.dataset.moduleId === moduleId;
        block.hidden = !isActive;
        block.classList.toggle('active', isActive);
      });

      const group = FIELD_GROUPS.find(item => item.id === moduleId) || {};
      document.getElementById('module-heading').textContent = group.title || 'Module';
      document.getElementById('module-description').textContent = group.description || 'Configure this module.';
      document.getElementById('page-title').textContent = group.title || 'Module';
      document.getElementById('crumb-title').textContent = group.title || 'Module';
    }

    document.querySelectorAll('.module-card').forEach(card => {
      card.addEventListener('click', () => {
        if (!document.getElementById('guild').value) {
          showToast('Choose a server first.');
          return;
        }
        showModule(card.dataset.module);
      });
    });

    document.getElementById('back-button').addEventListener('click', showOverview);

    document.querySelectorAll('.nav-btn').forEach(button => {
      button.addEventListener('click', () => {
        document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.toggle('active', btn === button));
        const view = button.dataset.view;
        if (view === 'overview') showOverview();
        if (view === 'modules') showOverview();
        if (view === 'system') document.getElementById('system-panel').scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    });

    const guildSelect = document.getElementById('guild');

    async function loadAuthStatus() {
      try {
        const data = await fetchJson('/api/auth-status');
        document.getElementById('top-status').textContent = data.authenticated ? 'Connected' : 'Not logged in';
        document.getElementById('stat-oauth').textContent = data.oauth_client_configured ? 'Connected' : 'Not configured';
        document.getElementById('stat-session').textContent = data.authenticated ? 'Active' : 'Inactive';
        setStatus('oauth-detail', 'oauth-bullet', data.oauth_client_configured ? 'Connected' : 'Not configured', data.oauth_client_configured ? 'ok' : 'bad');
        setStatus('session-detail', 'session-bullet', data.authenticated ? 'Logged in' : 'Not logged in', data.authenticated ? 'ok' : 'warn');
      } catch (error) {
        document.getElementById('top-status').textContent = 'Unavailable';
        document.getElementById('stat-oauth').textContent = 'Unknown';
        document.getElementById('stat-session').textContent = 'Unknown';
        setStatus('oauth-detail', 'oauth-bullet', 'Unavailable', 'bad');
      }
    }

    {% if logged_in %}
    async function loadGuilds() {
      try {
        const data = await fetchJson('/api/guilds');
        const guilds = data.guilds || [];
        guildSelect.innerHTML = '<option value="">Select a server…</option>';
        document.getElementById('stat-guild-count').textContent = String(guilds.length);
        for (const guild of guilds) {
          const option = document.createElement('option');
          option.value = guild.id;
          option.textContent = guild.name + (guild.configured ? ' · configured' : '');
          guildSelect.appendChild(option);
        }
        if (!guilds.length) {
          document.getElementById('guild-message').textContent = 'No manageable servers were found.';
          setStatus('guild-detail', 'guild-bullet', 'No servers found', 'warn');
        }
      } catch (error) {
        document.getElementById('guild-message').textContent = 'Could not load servers: ' + error.message;
        setStatus('guild-detail', 'guild-bullet', 'Load failed', 'bad');
      }
    }

    async function loadSettings() {
      const guildId = guildSelect.value;
      if (!guildId) {
        document.getElementById('guild-message').textContent = 'Choose a server to manage.';
        setStatus('guild-detail', 'guild-bullet', 'Waiting', 'warn');
        return;
      }
      const form = document.getElementById('guild-settings');
      form.hidden = false;
      document.getElementById('guild-message').textContent = 'Loading server settings…';
      try {
        const [channelData, settingsData] = await Promise.all([
          fetchJson(`/api/guilds/${encodeURIComponent(guildId)}/channels`),
          fetchJson(`/api/guilds/${encodeURIComponent(guildId)}/settings`),
        ]);

        const settings = settingsData.settings || {};
        const allChannels = channelData.channels || [];
        const channelFields = [
          'mod_log_channel_id', 'welcome_channel_id', 'leave_channel_id', 'honeypot_channel_id', 'captcha_channel_id',
          'afk_channel_id', 'suggestion_channel_id', 'application_channel_id', 'giveaway_channel_id', 'feedback_channel_id',
          'stats_channel_id', 'backup_channel_id', 'team_history_channel_id'
        ];

        for (const fieldName of channelFields) {
          const elem = document.getElementById(fieldName);
          if (!elem) continue;
          elem.innerHTML = '<option value="">Not set</option>';
          for (const channel of allChannels) {
            const opt = document.createElement('option');
            opt.value = channel.id;
            opt.textContent = '# ' + channel.name;
            elem.appendChild(opt);
          }
          if (settings[fieldName] && !allChannels.some(channel => channel.id === String(settings[fieldName]))) {
            const fallback = document.createElement('option');
            fallback.value = settings[fieldName];
            fallback.textContent = 'Saved channel (unavailable)';
            elem.appendChild(fallback);
          }
          elem.value = settings[fieldName] || '';
        }

        const formFields = form.querySelectorAll('[name]');
        formFields.forEach(field => {
          if (!field.name || channelFields.includes(field.name)) return;
          field.value = settings[field.name] ?? '';
        });

        document.getElementById('guild-message').textContent = 'Settings loaded successfully.';
        setStatus('guild-detail', 'guild-bullet', 'Ready', 'ok');
      } catch (error) {
        document.getElementById('guild-message').textContent = 'Could not load settings: ' + error.message;
        setStatus('guild-detail', 'guild-bullet', 'Load failed', 'bad');
      }
    }

    guildSelect.addEventListener('change', () => {
      document.getElementById('sidebar-server').textContent = guildSelect.selectedOptions[0]?.textContent || 'Select a server';
      showOverview();
      loadSettings();
    });

    document.getElementById('guild-settings').addEventListener('submit', async (event) => {
      event.preventDefault();
      const guildId = guildSelect.value;
      if (!guildId) {
        showToast('Choose a server before saving.');
        return;
      }

      const form = event.currentTarget;
      const payload = Object.fromEntries(new FormData(form).entries());
      for (const key of ['links_enabled', 'spam_enabled', 'raid_enabled', 'captcha_enabled', 'voice_xp_enabled', 'backup_enabled', 'team_role_changes_enabled', 'tickets_enabled']) {
        payload[key] = Number(payload[key] || 0);
      }
      for (const key of ['spam_limit', 'spam_window_seconds', 'raid_join_count', 'raid_window_seconds', 'voice_xp_per_minute', 'backup_interval_hours']) {
        payload[key] = Number(payload[key] || 0);
      }

      const saveButton = form.querySelector('button[type="submit"]');
      saveButton.disabled = true;
      saveButton.textContent = 'Saving…';
      try {
        await fetchJson(`/api/guilds/${encodeURIComponent(guildId)}/settings`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        document.getElementById('save-message').textContent = 'Saved successfully.';
        showToast('Settings saved successfully.');
      } catch (error) {
        document.getElementById('save-message').textContent = 'Save failed: ' + error.message;
        showToast('Could not save settings.');
      } finally {
        saveButton.disabled = false;
        saveButton.textContent = 'Save settings';
      }
    });

    loadGuilds();
    {% endif %}

    loadAuthStatus();

    const params = new URLSearchParams(window.location.search);
    if (params.get('login_error')) showToast('Discord login failed. Check OAuth settings.');
    if (params.get('login_success')) {
      showToast('Successfully signed in.');
      history.replaceState({}, '', window.location.pathname);
    }
  </script>
</body>
</html>
"""

if __name__ == "__main__":
    from waitress import serve

    serve(app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))))
