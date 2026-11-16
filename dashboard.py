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
    app.logger.warning("FLASK_SECRET_KEY is not set; OAuth sessions will not survive process restarts.")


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
        app.logger.error("Discord rejected the bot token while fetching guild channels (HTTP %s)", response.status_code)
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


@app.route("/")
def index():
    return render_template_string(
        DASHBOARD_HTML,
        logged_in=bool(session.get("discord_id")),
        username=session.get("username", ""),
    )


@app.route("/health")
def health_check():
    return jsonify({"ok": True})


@app.route("/api/auth-status")
def auth_status():
    # Kept for troubleshooting; raw diagnostics are not shown in the dashboard UI.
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
            rows = conn.execute(
                f"SELECT guild_id FROM guild_settings WHERE guild_id IN ({placeholders})", guild_ids
            ).fetchall()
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
            if not isinstance(payload, dict):
                abort(400, "JSON-Objekt erwartet.")
            channel_fields = ("mod_log_channel_id", "welcome_channel_id", "leave_channel_id")
            selected_ids = {str(payload.get(key, "")) for key in channel_fields if payload.get(key)}
            allowed_ids = {str(channel["id"]) for channel in fetch_text_channels(guild_id)}
            if not selected_ids.issubset(allowed_ids):
                abort(400, "Bitte wähle für alle Kanäle einen Textkanal dieses Servers aus.")
            values = {
                "mod_log_channel_id": str(payload.get("mod_log_channel_id", "")),
                "welcome_channel_id": str(payload.get("welcome_channel_id", "")),
                "leave_channel_id": str(payload.get("leave_channel_id", "")),
                "welcome_message": str(payload.get("welcome_message", "Willkommen {user} auf {server}!"))[:1900],
                "leave_message": str(payload.get("leave_message", "{user} hat den Server verlassen."))[:1900],
                "links_enabled": bounded_int(payload.get("links_enabled", 0), "links_enabled", 0, 1),
                "spam_enabled": bounded_int(payload.get("spam_enabled", 0), "spam_enabled", 0, 1),
                "spam_limit": bounded_int(payload.get("spam_limit", 5), "spam_limit", 2, 20),
                "spam_window_seconds": bounded_int(payload.get("spam_window_seconds", 8), "spam_window_seconds", 1, 120),
            }
            conn.execute(
                """INSERT INTO guild_settings (
                    guild_id, mod_log_channel_id, welcome_channel_id, leave_channel_id,
                    welcome_message, leave_message, links_enabled, spam_enabled,
                    spam_limit, spam_window_seconds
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
                (guild_id, *values.values()),
            )
            conn.commit()
        row = conn.execute("SELECT * FROM guild_settings WHERE guild_id=?", (guild_id,)).fetchone()
    return jsonify({"settings": dict(row) if row else {}})


DASHBOARD_HTML = """<!doctype html>
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#10131c">
  <title>Nexora | Dashboard</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #10131c;
      --panel: #181c28;
      --panel-soft: #1d2230;
      --line: rgba(255,255,255,.075);
      --text: #f3f4f8;
      --muted: #9da5b7;
      --accent: #9b8cff;
      --accent-2: #7162e8;
      --green: #58d6a4;
      --yellow: #f4c66a;
      --red: #ff858e;
      --radius: 18px;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; min-height: 100vh; color: var(--text);
      background: radial-gradient(ellipse at 75% -10%, rgba(116,98,232,.16), transparent 38%), var(--bg);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    button, input, select, textarea { font: inherit; }
    a { color: inherit; text-decoration: none; }
    .shell { display: grid; grid-template-columns: 248px minmax(0,1fr); min-height: 100vh; }
    .sidebar { position: sticky; top: 0; height: 100vh; padding: 26px 18px; border-right: 1px solid var(--line); background: rgba(17,20,30,.82); display: flex; flex-direction: column; }
    .brand { display:flex; align-items:center; gap:12px; padding: 4px 10px 32px; font-size: 19px; font-weight: 750; letter-spacing: -.5px; }
    .brand-mark { width: 36px; height: 36px; display:grid; place-items:center; border-radius:12px; color:#fff; background:linear-gradient(145deg,#b39cff,#6252db); box-shadow:0 7px 22px #7564e53b; font-size:17px; }
    .nav-label { padding: 0 11px; margin: 0 0 10px; text-transform: uppercase; letter-spacing: 1.2px; font-size: 10px; color: #777f91; font-weight: 800; }
    .nav { display:grid; gap:5px; }
    .nav a { display:flex; align-items:center; gap:12px; padding:11px 12px; border-radius:11px; color:#aab1c1; font-size:13px; transition:.18s ease; }
    .nav a:hover, .nav a.active { color:#fff; background:linear-gradient(90deg,rgba(145,127,255,.19),rgba(145,127,255,.07)); }
    .nav-icon { width:19px; text-align:center; font-size:16px; }
    .sidebar-bottom { margin-top:auto; }
    .help-box { padding:14px; border:1px solid var(--line); border-radius:14px; background:linear-gradient(145deg,#201e34,#191c29); }
    .help-box strong { font-size:12px; }
    .help-box p { margin:7px 0 0; color:var(--muted); font-size:11px; line-height:1.55; }
    .main { min-width:0; padding:0 38px 48px; }
    .topbar { height:76px; display:flex; align-items:center; justify-content:space-between; border-bottom:1px solid var(--line); gap:15px; }
    .crumb { color:var(--muted); font-size:12px; }
    .crumb b { color:#eef0f7; font-weight:600; }
    .top-actions { display:flex; align-items:center; gap:14px; }
    .live { display:flex; align-items:center; gap:8px; padding:7px 10px; border:1px solid var(--line); border-radius:20px; color:#c9d1df; font-size:11px; background:#ffffff05; }
    .live-dot { width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 10px #58d6a4; }
    .avatar { width:34px;height:34px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(145deg,#a796ff,#5d51d1);font-weight:750;font-size:12px; }
    .content { max-width:1180px; margin:0 auto; }
    .page-heading { display:flex; justify-content:space-between; align-items:flex-end; gap:18px; padding:32px 0 22px; }
    .eyebrow { color:var(--accent); text-transform:uppercase; font-weight:800; letter-spacing:1.6px; font-size:10px; }
    h1 { margin:8px 0 6px; font-size:30px; letter-spacing:-1.1px; }
    .subtitle { margin:0; color:var(--muted); font-size:13px; }
    .button { display:inline-flex; align-items:center; justify-content:center; gap:8px; min-height:39px; padding:0 15px; border:1px solid transparent; border-radius:10px; cursor:pointer; font-size:12px; font-weight:700; transition:.18s ease; }
    .button-primary { background:linear-gradient(135deg,#9b8cff,#7060e6); color:#fff; box-shadow:0 7px 18px #7968e52b; }
    .button-primary:hover { filter:brightness(1.09); transform:translateY(-1px); }
    .button-quiet { border-color:var(--line); background:#ffffff06; color:#d5d9e3; }
    .button-quiet:hover { background:#ffffff0d; }
    .banner { display:flex; align-items:center; justify-content:space-between; gap:20px; padding:23px 25px; border:1px solid #aa9aff30; border-radius:var(--radius); background:linear-gradient(110deg,#282644,#1e2030 68%,#24243b); overflow:hidden; position:relative; }
    .banner:after { content:""; position:absolute; width:240px;height:240px;border-radius:50%;right:12%;top:-180px;background:#a18eff17;filter:blur(4px); }
    .banner-copy { position:relative;z-index:1; }
    .banner h2 { margin:0 0 6px;font-size:17px;letter-spacing:-.3px; }
    .banner p { margin:0;color:#b5b6ca;font-size:12px;line-height:1.6; }
    .banner-art { position:relative;z-index:1;width:56px;height:56px;display:grid;place-items:center;border-radius:17px;background:#9c8bff20;border:1px solid #b0a5ff30;color:#c7bcff;font-size:25px;flex-shrink:0; }
    .stats { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:14px; margin:16px 0; }
    .stat-card, .panel { border:1px solid var(--line); border-radius:var(--radius); background:linear-gradient(145deg,#1b1f2c,#171b26); }
    .stat-card { min-height:105px; padding:17px 18px; }
    .stat-top { display:flex; align-items:center; justify-content:space-between; color:var(--muted); font-size:11px; }
    .stat-symbol { width:28px;height:28px;display:grid;place-items:center;border-radius:9px;background:#a08fff16;color:#b4a8ff;font-size:14px; }
    .stat-value { margin-top:10px;font-size:20px;font-weight:750;letter-spacing:-.5px; }
    .stat-note { margin-left:7px;color:var(--muted);font-size:10px;font-weight:500;letter-spacing:0; }
    .columns { display:grid; grid-template-columns:minmax(0,1.35fr) minmax(280px,.8fr); gap:15px; margin-top:15px; align-items:start; }
    .panel { padding:20px; }
    .panel-header { display:flex; align-items:flex-start; justify-content:space-between; gap:15px; margin-bottom:18px; }
    .panel-title { margin:0;font-size:14px;letter-spacing:-.2px; }
    .panel-desc { margin:5px 0 0;color:var(--muted);font-size:11px;line-height:1.5; }
    .guild-picker { width:min(250px,48%); }
    .field-grid { display:grid; grid-template-columns:1fr 1fr; gap:0 14px; }
    .field.full { grid-column:1/-1; }
    label { display:block;margin:11px 0 6px;color:#c8ccda;font-weight:650;font-size:11px; }
    input, select, textarea { width:100%; min-height:39px; border:1px solid #ffffff12; border-radius:9px; background:#111520; color:#edf0f7; padding:9px 11px; outline:none; font-size:12px; transition:border .16s,box-shadow .16s; }
    input:focus, select:focus, textarea:focus { border-color:#9888ff99;box-shadow:0 0 0 3px #9888ff18; }
    textarea { min-height:75px; resize:vertical; line-height:1.5; }
    .hint { margin:5px 0 0;color:#737c8e;font-size:10px; }
    .form-actions { display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:18px;padding-top:15px;border-top:1px solid var(--line); }
    #save-message { color:var(--muted);font-size:11px; }
    .activity-list { display:grid;gap:0; }
    .activity { display:flex;gap:12px;align-items:flex-start;padding:13px 0;border-bottom:1px solid var(--line); }
    .activity:last-child { border-bottom:0;padding-bottom:0; }
    .activity-icon { flex-shrink:0;width:30px;height:30px;border-radius:10px;display:grid;place-items:center;background:#a08fff14;color:#b6aaff;font-size:13px; }
    .activity strong { display:block;font-size:11px;font-weight:650; }
    .activity span { display:block;margin-top:4px;color:var(--muted);font-size:10px;line-height:1.5; }
    .status-line { display:flex;align-items:center;justify-content:space-between;padding:11px 0;border-bottom:1px solid var(--line);font-size:11px; }
    .status-line:last-child { border:0;padding-bottom:0; }
    .status-value { display:flex;align-items:center;gap:7px;color:#cbd2de; }
    .status-bullet { width:7px;height:7px;border-radius:50%;background:var(--green); }
    .status-bullet.warn { background:var(--yellow); }
    .status-bullet.bad { background:var(--red); }
    #guild-message { min-height:16px;margin:12px 0;color:var(--muted);font-size:11px; }
    .empty { color:var(--muted);font-size:11px;line-height:1.6; }
    .footer { margin-top:20px;padding:15px 3px;color:#747d8d;font-size:10px;display:flex;justify-content:space-between; }
    .toast { position:fixed;right:22px;bottom:22px;max-width:min(360px,calc(100vw - 32px));padding:12px 16px;border:1px solid var(--line);border-radius:12px;background:#222737;color:#f1f3f8;font-size:12px;box-shadow:0 12px 40px #0006;opacity:0;transform:translateY(8px);pointer-events:none;transition:.2s;z-index:10; }
    .toast.show { opacity:1;transform:translateY(0); }
    [hidden] { display:none !important; }
    @media(max-width:900px) { .shell{grid-template-columns:70px minmax(0,1fr)}.sidebar{padding:22px 10px;align-items:center}.brand{padding:4px 0 30px}.brand-name,.nav-label,.nav-text,.help-box{display:none}.nav{width:100%}.nav a{justify-content:center;padding:12px 5px}.nav-icon{font-size:18px}.main{padding:0 22px 35px}.columns{grid-template-columns:1fr} }
    @media(max-width:620px) { .shell{display:block}.sidebar{position:static;height:auto;width:100%;padding:10px 14px;border-right:0;border-bottom:1px solid var(--line);flex-direction:row;justify-content:space-between}.brand{padding:0}.brand-name{display:inline}.sidebar-bottom{display:none}.nav{display:flex;width:auto}.nav a{padding:9px}.nav-text{display:none}.main{padding:0 15px 25px}.topbar{height:58px}.page-heading{padding:24px 0 17px;align-items:flex-start;flex-direction:column}.page-heading h1{font-size:26px}.banner{padding:18px}.stats{grid-template-columns:1fr;gap:9px}.stat-card{min-height:84px}.columns{gap:11px}.panel{padding:16px}.field-grid{grid-template-columns:1fr}.field.full{grid-column:auto}.guild-picker{width:100%}.panel-header{flex-direction:column}.footer{gap:10px;flex-direction:column} }
    @media(prefers-reduced-motion:reduce) { *,*:before,*:after{scroll-behavior:auto!important;transition:none!important} }
  </style>
</head>
<body>
<div class="shell">
  <aside class="sidebar">
    <a class="brand" href="{{ url_for('index') }}"><span class="brand-mark">N</span><span class="brand-name">Nexora</span></a>
    <div style="width:100%">
      <p class="nav-label">Dashboard</p>
      <nav class="nav" aria-label="Hauptnavigation">
        <a class="active" href="#overview"><span class="nav-icon">◫</span><span class="nav-text">Übersicht</span></a>
        <a href="#settings-panel"><span class="nav-icon">⚙</span><span class="nav-text">Server-Einstellungen</span></a>
        <a href="#system-panel"><span class="nav-icon">��</span><span class="nav-text">Systemstatus</span></a>
      </nav>
    </div>
    <div class="sidebar-bottom"><div class="help-box"><strong>Alles im Blick.</strong><p>Verwalte deine Nexora-Servereinstellungen zentral an einem Ort.</p></div></div>
  </aside>

  <main class="main" id="overview">
    <header class="topbar">
      <div class="crumb">Workspace <span aria-hidden="true">/</span> <b>Übersicht</b></div>
      <div class="top-actions"><div class="live"><span class="live-dot"></span><span id="top-status">Verbindung wird geprüft</span></div>
      {% if logged_in %}<div class="avatar" title="{{ username }}">{{ username[:1]|upper }}</div>{% endif %}</div>
    </header>

    <div class="content">
      <section class="page-heading">
        <div><div class="eyebrow">Nexora Control Center</div><h1>Dashboard</h1><p class="subtitle">Verwalte deinen Server und behalte den Bot-Status im Blick.</p></div>
        {% if logged_in %}<a class="button button-quiet" href="{{ url_for('logout') }}">↪ &nbsp;Abmelden</a>{% else %}<a class="button button-primary" href="{{ url_for('login') }}">Mit Discord anmelden&nbsp; →</a>{% endif %}
      </section>

      <section class="banner">
        <div class="banner-copy"><h2>{% if logged_in %}Schön, dass du da bist, {{ username }}.{% else %}Willkommen bei Nexora.{% endif %}</h2>
          <p>{% if logged_in %}Dein Dashboard ist bereit. Wähle einen Server, um Einstellungen anzupassen.{% else %}Melde dich mit Discord an, um deine Server sicher zu verwalten.{% endif %}</p></div>
        <div class="banner-art" aria-hidden="true">✦</div>
      </section>

      <section class="stats" aria-label="Übersicht">
        <div class="stat-card"><div class="stat-top"><span>Discord-Verbindung</span><span class="stat-symbol">⌁</span></div><div class="stat-value" id="stat-oauth">Prüfung…</div></div>
        <div class="stat-card"><div class="stat-top"><span>Dashboard-Sitzung</span><span class="stat-symbol">◉</span></div><div class="stat-value" id="stat-session">Prüfung…</div></div>
        <div class="stat-card"><div class="stat-top"><span>Verwaltbare Server</span><span class="stat-symbol">♧</span></div><div class="stat-value"><span id="stat-guild-count">—</span><span class="stat-note">mit passenden Rechten</span></div></div>
      </section>

      <div class="columns">
        <section class="panel" id="settings-panel" {% if not logged_in %}hidden{% endif %}>
          <div class="panel-header"><div><h2 class="panel-title">Server-Einstellungen</h2><p class="panel-desc">Kanäle und Auto-Moderation für deinen Server konfigurieren.</p></div>
            <div class="guild-picker"><select id="guild" aria-label="Server auswählen"><option value="">Server werden geladen…</option></select></div></div>
          <p id="guild-message">Wähle einen Server aus, den du verwalten darfst.</p>
          <form id="guild-settings" hidden>
            <div class="field-grid">
              <div class="field"><label for="mod_log_channel_id">Moderationslog-Kanal</label><select id="mod_log_channel_id" name="mod_log_channel_id"><option value="">Nicht festgelegt</option></select><p class="hint">Hier erscheinen Moderationsereignisse.</p></div>
              <div class="field"><label for="welcome_channel_id">Willkommenskanal</label><select id="welcome_channel_id" name="welcome_channel_id"><option value="">Nicht festgelegt</option></select></div>
              <div class="field"><label for="leave_channel_id">Abschiedskanal</label><select id="leave_channel_id" name="leave_channel_id"><option value="">Nicht festgelegt</option></select></div>
              <div class="field"><label for="welcome_message">Willkommensnachricht</label><textarea id="welcome_message" name="welcome_message"></textarea><p class="hint">Platzhalter: {user}, {server}, {member_count}</p></div>
              <div class="field"><label for="leave_message">Abschiedsnachricht</label><textarea id="leave_message" name="leave_message"></textarea><p class="hint">Platzhalter: {user}, {server}, {member_count}</p></div>
              <div class="field"><label for="links_enabled">Link-Filter</label><select id="links_enabled" name="links_enabled"><option value="0">Deaktiviert</option><option value="1">Aktiviert</option></select></div>
              <div class="field"><label for="spam_enabled">Spam-Filter</label><select id="spam_enabled" name="spam_enabled"><option value="0">Deaktiviert</option><option value="1">Aktiviert</option></select></div>
              <div class="field"><label for="spam_limit">Spam-Limit</label><input id="spam_limit" name="spam_limit" type="number" min="2" max="20"><p class="hint">Nachrichten innerhalb des Zeitfensters.</p></div>
              <div class="field"><label for="spam_window_seconds">Zeitfenster (Sekunden)</label><input id="spam_window_seconds" name="spam_window_seconds" type="number" min="1" max="120"></div>
            </div>
            <div class="form-actions"><span id="save-message" role="status">Änderungen werden erst nach dem Speichern übernommen.</span><button class="button button-primary" type="submit">Änderungen speichern</button></div>
          </form>
        </section>

        <div>
          <section class="panel" id="system-panel">
            <div class="panel-header"><div><h2 class="panel-title">Systemstatus</h2><p class="panel-desc">Verbindung und Anmeldung im Überblick.</p></div></div>
            <div class="status-line"><span>Discord OAuth</span><span class="status-value"><i class="status-bullet" id="oauth-bullet"></i><span id="oauth-detail">Wird geprüft</span></span></div>
            <div class="status-line"><span>Dashboard-Sitzung</span><span class="status-value"><i class="status-bullet" id="session-bullet"></i><span id="session-detail">Wird geprüft</span></span></div>
            <div class="status-line"><span>Server-Einstellungen</span><span class="status-value"><i class="status-bullet warn" id="guild-bullet"></i><span id="guild-detail">Warte auf Anmeldung</span></span></div>
          </section>
          <section class="panel" style="margin-top:15px">
            <div class="panel-header"><div><h2 class="panel-title">Schnellhilfe</h2><p class="panel-desc">Damit die Einrichtung reibungslos klappt.</p></div></div>
            <div class="activity-list">
              <div class="activity"><div class="activity-icon">01</div><div><strong>Server auswählen</strong><span>Du brauchst Administrator- oder „Server verwalten“-Rechte.</span></div></div>
              <div class="activity"><div class="activity-icon">02</div><div><strong>Kanäle festlegen</strong><span>Der Bot muss auf dem Server sein, damit Kanäle geladen werden.</span></div></div>
              <div class="activity"><div class="activity-icon">03</div><div><strong>Änderungen speichern</strong><span>Der Bot übernimmt die gespeicherten Werte direkt.</span></div></div>
            </div>
          </section>
        </div>
      </div>
      <footer class="footer"><span>Nexora Dashboard</span><span>Sicher verbunden mit Discord</span></footer>
    </div>
  </main>
</div>
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<script>
  const loginError = new URLSearchParams(location.search).get('login_error');
  const loginSuccess = new URLSearchParams(location.search).get('login_success');
  const toast = document.getElementById('toast');
  let toastTimer;
  function showToast(message) {
    toast.textContent = message;
    toast.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove('show'), 3200);
  }
  if (loginError) showToast('Discord-Anmeldung fehlgeschlagen. Prüfe OAuth-Einstellungen.');
  if (loginSuccess) {
    showToast('Erfolgreich mit Discord angemeldet.');
    history.replaceState({}, '', location.pathname);
  }

  async function fetchJson(url, options = {}) {
    const response = await fetch(url, options);
    let data = {};
    try { data = await response.json(); } catch (_) {}
    if (!response.ok) throw new Error(data.error || data.message || `HTTP ${response.status}`);
    return data;
  }

  function setStatus(elementId, bulletId, text, state = 'ok') {
    const textElement = document.getElementById(elementId);
    textElement.textContent = text;
    const bullet = document.getElementById(bulletId);
    bullet.className = 'status-bullet' + (state === 'ok' ? '' : ` ${state}`);
  }

  async function loadAuth() {
    try {
      const data = await fetchJson('/api/auth-status');
      document.getElementById('top-status').textContent = data.authenticated ? 'Verbunden' : 'Nicht angemeldet';
      document.getElementById('stat-oauth').textContent = data.oauth_client_configured ? 'Verbunden' : 'Nicht eingerichtet';
      document.getElementById('stat-session').textContent = data.authenticated ? 'Aktiv' : 'Inaktiv';
      setStatus('oauth-detail', 'oauth-bullet', data.oauth_client_configured ? 'Verbunden' : 'Nicht eingerichtet', data.oauth_client_configured ? 'ok' : 'bad');
      setStatus('session-detail', 'session-bullet', data.authenticated ? 'Angemeldet' : 'Nicht angemeldet', data.authenticated ? 'ok' : 'warn');
      setStatus('guild-detail', 'guild-bullet', data.authenticated ? 'Bereit' : 'Warte auf Anmeldung', data.authenticated ? 'ok' : 'warn');
    } catch (error) {
      document.getElementById('top-status').textContent = 'Status nicht verfügbar';
      document.getElementById('stat-oauth').textContent = 'Unbekannt';
      document.getElementById('stat-session').textContent = 'Unbekannt';
      setStatus('oauth-detail', 'oauth-bullet', 'Nicht erreichbar', 'bad');
    }
  }

  async function loadGuilds() {
    try {
      const data = await fetchJson('/api/guilds');
      const select = document.getElementById('guild');
      select.innerHTML = '<option value="">Server auswählen…</option>';
      const guilds = data.guilds || [];
      document.getElementById('stat-guild-count').textContent = guilds.length;
      for (const guild of guilds) {
        const option = document.createElement('option');
        option.value = guild.id;
        option.textContent = guild.name + (guild.configured ? ' · eingerichtet' : '');
        select.appendChild(option);
      }
      if (!guilds.length) {
        document.getElementById('guild-message').textContent = 'Es wurden keine Server mit den nötigen Berechtigungen gefunden.';
        setStatus('guild-detail', 'guild-bullet', 'Keine Server gefunden', 'warn');
      }
    } catch (error) {
      document.getElementById('stat-guild-count').textContent = '—';
      document.getElementById('guild-message').textContent = 'Server konnten nicht geladen werden: ' + error.message;
      setStatus('guild-detail', 'guild-bullet', 'Fehler beim Laden', 'bad');
    }
  }

  async function loadSettings() {
    const guildId = document.getElementById('guild').value;
    const form = document.getElementById('guild-settings');
    const message = document.getElementById('guild-message');
    form.hidden = true;
    document.getElementById('save-message').textContent = 'Änderungen werden erst nach dem Speichern übernommen.';
    if (!guildId) {
      message.textContent = 'Wähle einen Server aus, den du verwalten darfst.';
      return;
    }
    message.textContent = 'Kanäle und Einstellungen werden geladen…';
    try {
      const [channelData, settingsData] = await Promise.all([
        fetchJson(`/api/guilds/${encodeURIComponent(guildId)}/channels`),
        fetchJson(`/api/guilds/${encodeURIComponent(guildId)}/settings`),
      ]);
      const settings = settingsData.settings || {};
      for (const key of ['mod_log_channel_id', 'welcome_channel_id', 'leave_channel_id']) {
        const select = document.getElementById(key);
        select.innerHTML = '<option value="">Nicht festgelegt</option>';
        for (const channel of channelData.channels || []) {
          const option = document.createElement('option');
          option.value = channel.id;
          option.textContent = '# ' + channel.name;
          select.appendChild(option);
        }
        if (settings[key] && !(channelData.channels || []).some(channel => channel.id === settings[key])) {
          const option = document.createElement('option');
          option.value = settings[key];
          option.textContent = 'Gespeicherter Kanal (nicht mehr verfügbar)';
          select.appendChild(option);
        }
        select.value = settings[key] || '';
      }
      for (const field of form.elements) {
        if (!field.name || ['mod_log_channel_id', 'welcome_channel_id', 'leave_channel_id'].includes(field.name)) continue;
        field.value = settings[field.name] ?? ({
          welcome_message: 'Willkommen {user} auf {server}!',
          leave_message: '{user} hat den Server verlassen.',
          spam_limit: 5,
          spam_window_seconds: 8,
        }[field.name] ?? '');
      }
      form.hidden = false;
      message.textContent = 'Einstellungen geladen. Passe die gewünschten Werte an.';
    } catch (error) {
      message.textContent = 'Kanäle oder Einstellungen konnten nicht geladen werden: ' + error.message;
    }
  }

  document.getElementById('guild').addEventListener('change', loadSettings);
  document.getElementById('guild-settings').addEventListener('submit', async event => {
    event.preventDefault();
    const guildId = document.getElementById('guild').value;
    if (!guildId) return;
    const payload = Object.fromEntries(new FormData(event.currentTarget).entries());
    for (const key of ['links_enabled', 'spam_enabled', 'spam_limit', 'spam_window_seconds']) payload[key] = Number(payload[key]);
    const saveButton = event.currentTarget.querySelector('button[type="submit"]');
    saveButton.disabled = true;
    saveButton.textContent = 'Wird gespeichert…';
    try {
      await fetchJson(`/api/guilds/${encodeURIComponent(guildId)}/settings`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
      });
      document.getElementById('save-message').textContent = 'Erfolgreich gespeichert.';
      showToast('Server-Einstellungen wurden gespeichert.');
    } catch (error) {
      document.getElementById('save-message').textContent = 'Speichern fehlgeschlagen: ' + error.message;
      showToast('Speichern fehlgeschlagen. Bitte Eingaben prüfen.');
    } finally {
      saveButton.disabled = false;
      saveButton.textContent = 'Änderungen speichern';
    }
  });

  loadAuth();
  {% if logged_in %}loadGuilds();{% endif %}
</script>
</body>
</html>"""


if __name__ == "__main__":
    from waitress import serve

    serve(app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))))
