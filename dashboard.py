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

CONFIG_DEFAULTS = {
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

if not SECRET_KEY:
    app.logger.warning("FLASK_SECRET_KEY is not set; OAuth sessions may not survive process restarts.")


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
                spam_window_seconds INTEGER NOT NULL DEFAULT 8)"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS guild_config (
                guild_id TEXT PRIMARY KEY,
                config_json TEXT NOT NULL DEFAULT '{}')"""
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
            if permissions & 0x8 or permissions & 0x20:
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
        abort(502, "Discord hat die Bot-Verbindung abgelehnt. Bitte Bot-Token und Berechtigungen prüfen.")
    if not response.ok:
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
    config = CONFIG_DEFAULTS.copy()
    with get_db_connection() as conn:
        row = conn.execute("SELECT config_json FROM guild_config WHERE guild_id=?", (guild_id,)).fetchone()
        if row:
            try:
                config.update(json.loads(row["config_json"]))
            except (TypeError, ValueError):
                app.logger.exception("Invalid guild_config for %s", guild_id)
    return config


def parse_payload(payload):
    if not isinstance(payload, dict):
        abort(400, "JSON-Objekt erwartet.")
    result = CONFIG_DEFAULTS.copy()

    bool_fields = {
        "links_enabled",
        "spam_enabled",
        "raid_enabled",
        "captcha_enabled",
        "voice_xp_enabled",
        "backup_enabled",
        "team_role_changes_enabled",
        "tickets_enabled",
    }
    int_fields = {
        "spam_limit": (2, 20),
        "spam_window_seconds": (1, 120),
        "raid_join_count": (2, 30),
        "raid_window_seconds": (5, 300),
        "voice_xp_per_minute": (1, 30),
        "backup_interval_hours": (1, 168),
    }

    for key in bool_fields:
        try:
            value = int(payload.get(key, result[key]))
        except (TypeError, ValueError):
            abort(400, f"{key} muss 0 oder 1 sein.")
        if value not in (0, 1):
            abort(400, f"{key} muss 0 oder 1 sein.")
        result[key] = value

    for key, (minimum, maximum) in int_fields.items():
        result[key] = bounded_int(payload.get(key, result[key]), key, minimum, maximum)

    for key, default in CONFIG_DEFAULTS.items():
        if key in bool_fields or key in int_fields:
            continue
        value = payload.get(key, default)
        if value is None:
            value = ""
        if isinstance(value, (dict, list)):
            result[key] = json.dumps(value, ensure_ascii=False)
        else:
            result[key] = str(value)[:2000]
    return result


@app.route("/")
def index():
    return render_template_string(DASHBOARD_HTML, logged_in=bool(session.get("discord_id")), username=session.get("username", ""))


@app.route("/health")
def health_check():
    return jsonify({"ok": True})


@app.route("/api/auth-status")
def auth_status():
    return jsonify({
        "authenticated": bool(session.get("discord_id")),
        "username": session.get("username"),
        "discord_id_present": bool(session.get("discord_id")),
        "session_backend": app.config["SESSION_TYPE"],
        "flask_secret_configured": bool(SECRET_KEY),
        "oauth_client_configured": bool(CLIENT_ID and CLIENT_SECRET),
        "redirect_uri_configured": bool(REDIRECT_URI),
        "secure_cookie": app.config["SESSION_COOKIE_SECURE"],
    })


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
        app.logger.warning("OAuth callback state validation failed; check session cookie and stable FLASK_SECRET_KEY.")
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
        user_response.raise_for_status()
        guild_response = requests.get(f"{DISCORD_API}/users/@me/guilds", headers=headers, timeout=15)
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
    permitted = []
    for guild in session.get("guilds", []):
        permissions = int(guild.get("permissions", "0"))
        if permissions & (0x8 | 0x20):
            permitted.append(guild)
    guild_ids = [guild["id"] for guild in permitted]
    saved = set()
    if guild_ids:
        placeholders = ",".join("?" for _ in guild_ids)
        with get_db_connection() as conn:
            rows = conn.execute(f"SELECT guild_id FROM guild_config WHERE guild_id IN ({placeholders})", guild_ids).fetchall()
        saved = {row["guild_id"] for row in rows}
    return jsonify({
        "guilds": [
            {"id": guild["id"], "name": guild.get("name", "Unbenannter Server"), "configured": guild["id"] in saved}
            for guild in permitted
        ]
    })


@app.route("/api/guilds/<guild_id>/channels")
@require_login
def list_guild_channels(guild_id):
    manageable_guild(guild_id)
    return jsonify({
        "channels": [
            {"id": str(channel["id"]), "name": channel.get("name", "textkanal"), "type": channel["type"]}
            for channel in fetch_text_channels(guild_id)
        ]
    })


@app.route("/api/guilds/<guild_id>/settings", methods=["GET", "POST"])
@require_login
def guild_settings(guild_id):
    manageable_guild(guild_id)
    with get_db_connection() as conn:
        if request.method == "POST":
            payload = request.get_json(silent=True)
            sanitized = parse_payload(payload)
            if "mod_log_channel_id" in payload or "welcome_channel_id" in payload or "leave_channel_id" in payload:
                channel_fields = {"mod_log_channel_id", "welcome_channel_id", "leave_channel_id"}
                selected_ids = {str(payload.get(key, "")) for key in channel_fields if payload.get(key)}
                allowed_ids = {str(channel["id"]) for channel in fetch_text_channels(guild_id)}
                if not selected_ids.issubset(allowed_ids):
                    abort(400, "Bitte wähle für alle Kanäle einen Textkanal dieses Servers aus.")
            conn.execute(
                "INSERT INTO guild_config (guild_id, config_json) VALUES (?, ?) ON CONFLICT(guild_id) DO UPDATE SET config_json=excluded.config_json",
                (guild_id, json.dumps(sanitized, ensure_ascii=False)),
            )
            conn.commit()
        row = conn.execute("SELECT config_json FROM guild_config WHERE guild_id=?", (guild_id,)).fetchone()
    if row:
        try:
            config = json.loads(row["config_json"])
        except (TypeError, ValueError):
            config = { }
    else:
        config = {}
    return jsonify({"settings": config})


DASHBOARD_HTML = """<!doctype html>
<html lang="de">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Nexora Pro Dashboard</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #0b1020;
      --bg-soft: #121a2c;
      --panel: #171f2f;
      --panel-2: #1d2640;
      --line: rgba(255,255,255,0.08);
      --text: #edf2ff;
      --muted: #a8b3cf;
      --primary: #8e7dff;
      --primary-2: #6b63ee;
      --success: #4dd3a8;
      --warning: #f8c76a;
      --danger: #ff7d7d;
      --radius: 18px;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; background: radial-gradient(circle at top, rgba(142,125,255,0.18), transparent 30%), var(--bg); color: var(--text);
      font-family: Inter, "Segoe UI", sans-serif;
    }
    a { text-decoration: none; color: inherit; }
    button, input, select, textarea { font: inherit; }
    .shell { display: grid; grid-template-columns: 250px 1fr; min-height: 100vh; }
    .sidebar {
      background: rgba(15,20,31,0.88); border-right: 1px solid var(--line); padding: 24px 18px; position: sticky; top: 0; height: 100vh;
    }
    .brand { display:flex; align-items:center; gap:12px; padding: 6px 8px 28px; font-size: 1.1rem; font-weight: 800; }
    .brand-mark {
      width: 34px; height: 34px; border-radius: 12px; display:grid; place-items:center;
      background: linear-gradient(135deg, var(--primary), var(--primary-2)); box-shadow: 0 12px 28px rgba(110, 99, 238, 0.35);
    }
    .nav-label { color: var(--muted); text-transform: uppercase; letter-spacing: .1em; font-size: 11px; margin: 24px 12px 10px; }
    .nav a {
      display:flex; align-items:center; gap:8px; padding: 11px 12px; border-radius: 12px; color: var(--muted); transition: all .15s ease;
    }
    .nav a:hover, .nav a.active { background: rgba(142,125,255,0.1); color: var(--text); }
    .sidebar-help {
      margin-top: auto; background: linear-gradient(145deg, rgba(142,125,255,0.12), rgba(255,255,255,0.02)); border: 1px solid var(--line); border-radius: 16px; padding: 14px 12px;
    }
    .main { padding: 0 30px 40px; }
    .topbar { display:flex; justify-content:space-between; align-items:center; border-bottom: 1px solid var(--line); height: 78px; }
    .crumb { color: var(--muted); font-size: 12px; }
    .user-box { display:flex; align-items:center; gap:12px; }
    .avatar {
      width: 34px; height: 34px; border-radius: 50%; display:grid; place-items:center; background: linear-gradient(135deg, var(--primary), var(--primary-2)); font-weight: 700;
    }
    .status-pill { padding: 7px 10px; border-radius: 999px; border:1px solid var(--line); background: rgba(255,255,255,0.02); font-size: 12px; }
    .content { max-width: 1200px; margin: 0 auto; }
    .hero { margin-top: 22px; display:flex; align-items:flex-end; justify-content:space-between; gap:20px; }
    .eyebrow { color: var(--primary); text-transform: uppercase; letter-spacing: .16em; font-size: 11px; font-weight: 700; }
    h1 { margin: 8px 0 6px; font-size: clamp(2rem, 3vw, 3rem); letter-spacing: -0.06em; }
    .subtitle { color: var(--muted); margin: 0; }
    .stats { display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 14px; margin-top: 26px; }
    .stat { background: linear-gradient(180deg, rgba(255,255,255,0.02), rgba(255,255,255,0.01)); border: 1px solid var(--line); border-radius: var(--radius); padding: 18px; }
    .stat .label { color: var(--muted); font-size: 11px; }
    .stat .value { font-size: 1.8rem; font-weight: 800; letter-spacing: -0.05em; margin-top: 12px; }
    .grid { display:grid; grid-template-columns: 1.3fr .7fr; gap: 18px; margin-top: 22px; }
    .panel {
      background: linear-gradient(180deg, rgba(255,255,255,0.02), rgba(255,255,255,0.01));
      border:1px solid var(--line); border-radius: var(--radius); padding: 18px 18px 12px;
    }
    .panel-header { display:flex; align-items:flex-start; justify-content:space-between; gap: 12px; margin-bottom: 16px; }
    .panel h2 { margin: 0; font-size: 1.05rem; }
    .panel p { color: var(--muted); margin: 6px 0 0; font-size: 12px; }
    .select-wrap { min-width: 260px; }
    select, input, textarea {
      width: 100%; border:1px solid rgba(255,255,255,0.1); background: rgba(11,16,32,0.7); color: var(--text); border-radius: 10px; padding: 10px 12px; outline: none;
    }
    textarea { min-height: 70px; resize: vertical; }
    .field-grid { display:grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 12px 16px; }
    .field { margin-bottom: 10px; }
    .field label { display:block; font-size: 11px; color: var(--muted); margin-bottom: 6px; }
    .full { grid-column: 1 / -1; }
    .form-actions { display:flex; justify-content:space-between; align-items:center; gap: 12px; margin-top: 16px; padding-top: 14px; border-top: 1px solid var(--line); }
    #save-message { font-size: 11px; color: var(--muted); }
    .button { display:inline-flex; align-items:center; justify-content:center; min-height: 38px; padding: 0 14px; border-radius: 10px; background: linear-gradient(135deg, var(--primary), var(--primary-2)); border: 0; color: white; font-weight: 700; cursor: pointer; }
    .button.secondary { background: rgba(255,255,255,0.04); border:1px solid var(--line); }
    .tabs { display:flex; gap:8px; flex-wrap: wrap; margin: 12px 0 18px; }
    .tab { padding: 8px 12px; border-radius: 10px; background: rgba(255,255,255,0.02); border: 1px solid var(--line); color: var(--muted); cursor:pointer; }
    .tab.active { background: rgba(142,125,255,0.12); color: var(--text); border-color: rgba(142,125,255,0.4); }
    .tab-panel { display:none; }
    .tab-panel.active { display:block; }
    .status-row { display:flex; justify-content:space-between; align-items:center; padding: 11px 0; border-bottom:1px solid var(--line); }  
    .status-row:last-child { border-bottom: 0; }
    .dot { width: 9px; height: 9px; border-radius: 50%; display:inline-block; }
    .dot.ok { background: var(--success); }
    .dot.warn { background: var(--warning); }
    .dot.bad { background: var(--danger); }
    .muted { color:var(--muted); }
    .toast { position: fixed; right: 28px; bottom: 28px; padding: 12px 16px; background: rgba(19,25,38,0.92); border:1px solid var(--line); border-radius: 12px; opacity:0; transform:translateY(8px); transition:all .2s ease; }
    .toast.show { opacity:1; transform:translateY(0); }
    [hidden] { display:none !important; }
    @media (max-width: 980px) {
      .shell { grid-template-columns: 1fr; }
      .sidebar { position: static; height: auto; border-right: 0; border-bottom: 1px solid var(--line); }
      .grid, .stats, .field-grid { grid-template-columns: 1fr; }
      .hero { display:block; }
      .select-wrap { min-width: 0; }
    }
  </style>
</head>
<body>
  <div class="shell">
    <aside class="sidebar">
      <div class="brand"><span class="brand-mark">N</span><span>Nexora</span></div>
      <div class="nav">
        <div class="nav-label">Dashboard</div>
        <a href="#overview" class="active">Overview</a>
        <a href="#settings">Server settings</a>
        <a href="#system">System</a>
      </div>
      <div class="sidebar-help">
        <strong>Everything under control.</strong>
        <div class="muted" style="margin-top:6px; font-size:12px;">Manage moderation, support, tickets and automation centrally.</div>
      </div>
    </aside>

    <main class="main">
      <header class="topbar">
        <div class="crumb">Workspace / <strong>Nexora Pro</strong></div>
        <div class="user-box">
          <div class="status-pill" id="top-status">Checking connection…</div>
          {% if logged_in %}<div class="avatar" title="{{ username }}">{{ username[:1]|upper }}</div>{% endif %}
        </div>
      </header>

      <div class="content" id="overview">
        <section class="hero">
          <div>
            <div class="eyebrow">Nexora Control Center</div>
            <h1>Dashboard</h1>
            <p class="subtitle">Moderation, support, team features and server automation in one place.</p>
          </div>
          {% if logged_in %}<a class="button secondary" href="{{ url_for('logout') }}">Log out</a>{% else %}<a class="button" href="{{ url_for('login') }}">Login with Discord</a>{% endif %}
        </section>

        <section class="stats">
          <div class="stat"><div class="label">Discord OAuth</div><div class="value" id="stat-oauth">Checking…</div></div>
          <div class="stat"><div class="label">Session</div><div class="value" id="stat-session">Checking…</div></div>
          <div class="stat"><div class="label">Managed guilds</div><div class="value" id="stat-guild-count">0</div></div>
          <div class="stat"><div class="label">Status</div><div class="value" id="stat-status">Idle</div></div>
        </section>

        <div class="grid">
          <section class="panel" id="settings">
            <div class="panel-header">
              <div>
                <h2>Server configuration</h2>
                <p>Moderation, support, tickets, roles and automation.</p>
              </div>
              <div class="select-wrap">
                <select id="guild"><option value="">Loading guilds…</option></select>
              </div>
            </div>

            <p id="guild-message" class="muted">Choose a server you can manage.</p>

            <div class="tabs">
              <button class="tab active" type="button" data-tab="general">General</button>
              <button class="tab" type="button" data-tab="moderation">Moderation</button>
              <button class="tab" type="button" data-tab="support">Support</button>
              <button class="tab" type="button" data-tab="automation">Automation</button>
            </div>

            <form id="guild-settings" hidden>
              <div class="tab-panel active" data-panel="general">
                <div class="field-grid">
                  <div class="field"><label for="mod_log_channel_id">Mod log channel</label><select id="mod_log_channel_id" name="mod_log_channel_id"></select></div>
                  <div class="field"><label for="welcome_channel_id">Welcome channel</label><select id="welcome_channel_id" name="welcome_channel_id"></select></div>
                  <div class="field"><label for="leave_channel_id">Leave channel</label><select id="leave_channel_id" name="leave_channel_id"></select></div>
                  <div class="field"><label for="ticket_category_id">Ticket category</label><select id="ticket_category_id" name="ticket_category_id"></select></div>
                  <div class="field full"><label for="welcome_message">Welcome message</label><textarea id="welcome_message" name="welcome_message"></textarea></div>
                  <div class="field full"><label for="leave_message">Leave message</label><textarea id="leave_message" name="leave_message"></textarea></div>
                  <div class="field"><label for="verification_role_id">Verification role</label><input id="verification_role_id" name="verification_role_id" type="text" /></div>
                  <div class="field"><label for="support_ping_role_id">Support ping role</label><input id="support_ping_role_id" name="support_ping_role_id" type="text" /></div>
                  <div class="field full"><label for="verification_message">Verification message</label><textarea id="verification_message" name="verification_message"></textarea></div>
                </div>
              </div>

              <div class="tab-panel" data-panel="moderation">
                <div class="field-grid">
                  <div class="field"><label for="links_enabled">Link filter</label><select id="links_enabled" name="links_enabled"><option value="0">Disabled</option><option value="1">Enabled</option></select></div>
                  <div class="field"><label for="spam_enabled">Spam filter</label><select id="spam_enabled" name="spam_enabled"><option value="0">Disabled</option><option value="1">Enabled</option></select></div>
                  <div class="field"><label for="spam_limit">Spam limit</label><input id="spam_limit" name="spam_limit" type="number" min="2" max="20" /></div>
                  <div class="field"><label for="spam_window_seconds">Spam window (sec)</label><input id="spam_window_seconds" name="spam_window_seconds" type="number" min="1" max="120" /></div>
                  <div class="field"><label for="raid_enabled">Raid detection</label><select id="raid_enabled" name="raid_enabled"><option value="0">Disabled</option><option value="1">Enabled</option></select></div>
                  <div class="field"><label for="raid_join_count">Raid join count</label><input id="raid_join_count" name="raid_join_count" type="number" min="2" max="30" /></div>
                  <div class="field"><label for="raid_window_seconds">Raid window (sec)</label><input id="raid_window_seconds" name="raid_window_seconds" type="number" min="5" max="300" /></div>
                  <div class="field"><label for="honeypot_channel_id">Honeypot channel</label><select id="honeypot_channel_id" name="honeypot_channel_id"></select></div>
                  <div class="field"><label for="autorole_id">Auto-role</label><input id="autorole_id" name="autorole_id" type="text" /></div>
                  <div class="field"><label for="team_history_channel_id">Team change log</label><select id="team_history_channel_id" name="team_history_channel_id"></select></div>
                  <div class="field"><label for="team_role_changes_enabled">Log role changes</label><select id="team_role_changes_enabled" name="team_role_changes_enabled"><option value="0">Disabled</option><option value="1">Enabled</option></select></div>
                </div>
              </div>

              <div class="tab-panel" data-panel="support">
                <div class="field-grid">
                  <div class="field"><label for="tickets_enabled">Tickets enabled</label><select id="tickets_enabled" name="tickets_enabled"><option value="1">Enabled</option><option value="0">Disabled</option></select></div>
                  <div class="field"><label for="ticket_support_role_id">Ticket support role</label><input id="ticket_support_role_id" name="ticket_support_role_id" type="text" /></div>
                  <div class="field"><label for="suggestion_channel_id">Suggestion channel</label><select id="suggestion_channel_id" name="suggestion_channel_id"></select></div>
                  <div class="field"><label for="application_channel_id">Application channel</label><select id="application_channel_id" name="application_channel_id"></select></div>
                  <div class="field"><label for="giveaway_channel_id">Giveaway channel</label><select id="giveaway_channel_id" name="giveaway_channel_id"></select></div>
                  <div class="field"><label for="feedback_channel_id">Feedback channel</label><select id="feedback_channel_id" name="feedback_channel_id"></select></div>
                  <div class="field full"><label for="support_hours">Support hours</label><textarea id="support_hours" name="support_hours"></textarea></div>
                </div>
              </div>

              <div class="tab-panel" data-panel="automation">
                <div class="field-grid">
                  <div class="field"><label for="captcha_enabled">Captcha enabled</label><select id="captcha_enabled" name="captcha_enabled"><option value="0">Disabled</option><option value="1">Enabled</option></select></div>
                  <div class="field"><label for="captcha_channel_id">Captcha channel</label><select id="captcha_channel_id" name="captcha_channel_id"></select></div>
                  <div class="field"><label for="afk_channel_id">AFK channel</label><select id="afk_channel_id" name="afk_channel_id"></select></div>
                  <div class="field"><label for="voice_role_id">Voice role</label><input id="voice_role_id" name="voice_role_id" type="text" /></div>
                  <div class="field"><label for="voice_xp_enabled">Voice XP</label><select id="voice_xp_enabled" name="voice_xp_enabled"><option value="0">Disabled</option><option value="1">Enabled</option></select></div>
                  <div class="field"><label for="voice_xp_per_minute">Voice XP / minute</label><input id="voice_xp_per_minute" name="voice_xp_per_minute" type="number" min="1" max="30" /></div>
                  <div class="field"><label for="backup_channel_id">Backup channel</label><select id="backup_channel_id" name="backup_channel_id"></select></div>
                  <div class="field"><label for="backup_interval_hours">Backup interval (h)</label><input id="backup_interval_hours" name="backup_interval_hours" type="number" min="1" max="168" /></div>
                  <div class="field"><label for="backup_enabled">Backups enabled</label><select id="backup_enabled" name="backup_enabled"><option value="0">Disabled</option><option value="1">Enabled</option></select></div>
                  <div class="field full"><label for="reaction_roles">Reaction roles (JSON)</label><textarea id="reaction_roles" name="reaction_roles"></textarea></div>
                  <div class="field full"><label for="team_roles">Team roles (JSON)</label><textarea id="team_roles" name="team_roles"></textarea></div>
                </div>
              </div>

              <div class="form-actions">
                <span id="save-message" role="status">Changes are applied after saving.</span>
                <button class="button" type="submit">Save changes</button>
              </div>
            </form>
          </section>

          <aside class="panel" id="system">
            <div class="panel-header">
              <div><h2>System status</h2><p>Connection overview</p></div>
            </div>
            <div class="status-row"><span>Discord OAuth</span><span><span class="dot" id="oauth-dot"></span> <span id="oauth-detail">Checking…</span></span></div>
            <div class="status-row"><span>Dashboard session</span><span><span class="dot" id="session-dot"></span> <span id="session-detail">Checking…</span></span></div>
            <div class="status-row"><span>Server config</span><span><span class="dot" id="guild-dot"></span> <span id="guild-detail">Waiting…</span></span></div>
            <div class="status-row"><span>Bot status</span><span><span class="dot" id="bot-dot"></span> <span id="bot-detail">Connected</span></span></div>
          </aside>
        </div>
      </div>
    </main>
  </div>

  <div class="toast" id="toast" role="status" aria-live="polite"></div>

  <script>
    const channelFields = ['mod_log_channel_id', 'welcome_channel_id', 'leave_channel_id', 'ticket_category_id', 'honeypot_channel_id', 'team_history_channel_id', 'suggestion_channel_id', 'application_channel_id', 'giveaway_channel_id', 'feedback_channel_id', 'captcha_channel_id', 'afk_channel_id', 'backup_channel_id'];
    const tabButtons = document.querySelectorAll('.tab');
    const tabPanels = document.querySelectorAll('.tab-panel');

    tabButtons.forEach(button => {
      button.addEventListener('click', () => {
        tabButtons.forEach(el => el.classList.toggle('active', el === button));
        tabPanels.forEach(panel => panel.classList.toggle('active', panel.dataset.panel === button.dataset.tab));
      });
    });

    function toast(message) {
      const box = document.getElementById('toast');
      box.textContent = message;
      box.classList.add('show');
      clearTimeout(window.toastTimer);
      window.toastTimer = setTimeout(() => box.classList.remove('show'), 2800);
    }

    function setStatus(dotId, detailId, text, type='ok') {
      const dot = document.getElementById(dotId);
      dot.className = 'dot ' + (type === 'ok' ? 'ok' : type === 'warn' ? 'warn' : 'bad');
      const el = document.getElementById(detailId);
      if (el) el.textContent = text;
    }

    async function fetchJson(url, options = {}) {
      const response = await fetch(url, options);
      let data = {};
      try { data = await response.json(); } catch (_) {}
      if (!response.ok) throw new Error(data.error || data.message || `HTTP ${response.status}`);
      return data;
    }

    async function loadAuth() {
      try {
        const data = await fetchJson('/api/auth-status');
        document.getElementById('top-status').textContent = data.authenticated ? 'Connected' : 'Not logged in';
        document.getElementById('stat-oauth').textContent = data.oauth_client_configured ? 'Connected' : 'Not configured';
        document.getElementById('stat-session').textContent = data.authenticated ? 'Active' : 'Inactive';
        document.getElementById('stat-status').textContent = data.authenticated ? 'Ready' : 'Waiting';
        setStatus('oauth-dot', 'oauth-detail', data.oauth_client_configured ? 'Connected' : 'Missing configuration', data.oauth_client_configured ? 'ok' : 'bad');
        setStatus('session-dot', 'session-detail', data.authenticated ? 'Logged in' : 'Not logged in', data.authenticated ? 'ok' : 'warn');
      } catch (error) {
        document.getElementById('top-status').textContent = 'Status unavailable';
        document.getElementById('stat-oauth').textContent = 'Unknown';
        setStatus('oauth-dot', 'oauth-detail', 'Unavailable', 'bad');
      }
    }

    function populateSelect(select, values, currentValue = '') {
      const existing = Array.from(select.options).map(o => o.value);
      select.innerHTML = '<option value="">Not set</option>';
      for (const value of values) {
        const option = document.createElement('option');
        option.value = value.id;
        option.textContent = '# ' + value.name;
        select.appendChild(option);
      }
      if (currentValue && !values.some(v => v.id === currentValue)) {
        const fallback = document.createElement('option');
        fallback.value = currentValue;
        fallback.textContent = 'Previously saved (not available)';
        select.appendChild(fallback);
      }
      select.value = currentValue || '';
    }

    async function loadGuilds() {
      try {
        const data = await fetchJson('/api/guilds');
        const select = document.getElementById('guild');
        const guilds = data.guilds || [];
        document.getElementById('stat-guild-count').textContent = guilds.length;
        select.innerHTML = '<option value="">Select a server…</option>';
        for (const guild of guilds) {
          const option = document.createElement('option');
          option.value = guild.id;
          option.textContent = guild.name + (guild.configured ? ' · configured' : '');
          select.appendChild(option);
        }
        if (!guilds.length) {
          document.getElementById('guild-message').textContent = 'No servers with the required permissions were found.';
        }
      } catch (error) {
        document.getElementById('guild-message').textContent = 'Could not load servers: ' + error.message;
      }
    }

    async function loadSettings() {
      const guildId = document.getElementById('guild').value;
      const form = document.getElementById('guild-settings');
      const message = document.getElementById('guild-message');
      form.hidden = true;
      if (!guildId) {
        message.textContent = 'Choose a server to manage.';
        return;
      }
      message.textContent = 'Loading settings…';
      try {
        const [channelsData, settingsData] = await Promise.all([
          fetchJson(`/api/guilds/${encodeURIComponent(guildId)}/channels`),
          fetchJson(`/api/guilds/${encodeURIComponent(guildId)}/settings`),
        ]);
        const channels = channelsData.channels || [];
        const settings = settingsData.settings || {};

        for (const key of channelFields) {
          const select = document.getElementById(key);
          if (!select) continue;
          populateSelect(select, channels, settings[key] || '');
        }

        const allNames = Array.from(form.elements).map(el => el.name).filter(Boolean);
        for (const field of form.elements) {
          if (!field.name) continue;
          if (channelFields.includes(field.name)) continue;
          if (field.type === 'select-one') {
            field.value = settings[field.name] ?? field.value;
          } else if (field.type === 'textarea' || field.type === 'text' || field.type === 'number') {
            const value = settings[field.name];
            field.value = value ?? '';
          }
        }

        form.hidden = false;
        message.textContent = 'Settings loaded.';
      } catch (error) {
        message.textContent = 'Could not load settings: ' + error.message;
      }
    }

    document.getElementById('guild').addEventListener('change', loadSettings);

    document.getElementById('guild-settings').addEventListener('submit', async event => {
      event.preventDefault();
      const guildId = document.getElementById('guild').value;
      if (!guildId) return;
      const payload = Object.fromEntries(new FormData(event.currentTarget).entries());
      for (const key of ['links_enabled', 'spam_enabled', 'raid_enabled', 'captcha_enabled', 'voice_xp_enabled', 'backup_enabled', 'team_role_changes_enabled', 'tickets_enabled']) {
        payload[key] = Number(payload[key]);
      }
      for (const key of ['spam_limit', 'spam_window_seconds', 'raid_join_count', 'raid_window_seconds', 'voice_xp_per_minute', 'backup_interval_hours']) {
        payload[key] = Number(payload[key]);
      }
      const submitButton = event.currentTarget.querySelector('button[type="submit"]');
      submitButton.disabled = true;
      submitButton.textContent = 'Saving…';
      try {
        await fetchJson(`/api/guilds/${encodeURIComponent(guildId)}/settings`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        document.getElementById('save-message').textContent = 'Saved successfully.';
        toast('Server settings saved.');
      } catch (error) {
        document.getElementById('save-message').textContent = 'Failed: ' + error.message;
        toast('Saving failed. Check your values.');
      } finally {
        submitButton.disabled = false;
        submitButton.textContent = 'Save changes';
      }
    });

    const loginError = new URLSearchParams(location.search).get('login_error');
    const loginSuccess = new URLSearchParams(location.search).get('login_success');
    if (loginError) toast('Discord login failed. Check OAuth settings.');
    if (loginSuccess) {
      toast('Successfully logged in with Discord.');
      history.replaceState({}, '', location.pathname);
    }

    loadAuth();
    {% if logged_in %}loadGuilds();{% endif %}
  </script>
</body>
</html>"""


if __name__ == "__main__":
    from waitress import serve
    serve(app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))))
