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

DEFAULTS = {
    "mod_log_channel_id": "", "welcome_channel_id": "", "leave_channel_id": "",
    "welcome_message": "Willkommen {user} auf {server}!", "leave_message": "{user} hat den Server verlassen.",
    "links_enabled": 0, "spam_enabled": 0, "spam_limit": 5, "spam_window_seconds": 8,
    "raid_enabled": 0, "raid_join_count": 8, "raid_window_seconds": 30,
    "honeypot_channel_id": "", "autorole_id": "", "captcha_enabled": 0,
    "captcha_channel_id": "", "reaction_roles": "{}", "afk_channel_id": "",
    "voice_xp_enabled": 0, "voice_xp_per_minute": 1, "voice_role_id": "",
    "suggestion_channel_id": "", "application_channel_id": "", "giveaway_channel_id": "",
    "feedback_channel_id": "", "stats_channel_id": "", "ticket_category_id": "",
    "support_ping_role_id": "", "support_hours": "", "team_roles": "[]",
    "backup_channel_id": "", "backup_interval_hours": 24, "backup_enabled": 0,
    "team_history_channel_id": "", "team_role_changes_enabled": 0,
    "verification_role_id": "", "verification_message": "Bitte verifiziere dich, um Zugang zu erhalten.",
    "tickets_enabled": 1, "ticket_support_role_id": "",
}

BOOL_FIELDS = {"links_enabled", "spam_enabled", "raid_enabled", "captcha_enabled", "voice_xp_enabled", "backup_enabled", "team_role_changes_enabled", "tickets_enabled"}
INT_FIELDS = {"spam_limit": (2, 20), "spam_window_seconds": (1, 120), "raid_join_count": (2, 30), "raid_window_seconds": (5, 300), "voice_xp_per_minute": (1, 30), "backup_interval_hours": (1, 168)}
CHANNEL_FIELDS = {"mod_log_channel_id", "welcome_channel_id", "leave_channel_id", "honeypot_channel_id", "captcha_channel_id", "afk_channel_id", "suggestion_channel_id", "application_channel_id", "giveaway_channel_id", "feedback_channel_id", "stats_channel_id", "backup_channel_id", "team_history_channel_id"}

FIELD_GROUPS = [
    {"id": "welcome", "title": "Welcome & logs", "description": "Greeting messages and event logging", "fields": [
        ("mod_log_channel_id", "Moderation log channel", "channel"), ("welcome_channel_id", "Welcome channel", "channel"), ("leave_channel_id", "Leave channel", "channel"),
        ("welcome_message", "Welcome message", "textarea"), ("leave_message", "Leave message", "textarea")], "icon": "✦"},
    {"id": "moderation", "title": "Auto moderation", "description": "Filters and raid detection", "fields": [
        ("links_enabled", "Link filter", "toggle"), ("spam_enabled", "Spam filter", "toggle"), ("spam_limit", "Spam message limit", "number"), ("spam_window_seconds", "Spam time window (sec)", "number"),
        ("raid_enabled", "Raid detection", "toggle"), ("raid_join_count", "Raid join threshold", "number"), ("raid_window_seconds", "Raid time window (sec)", "number"),
        ("honeypot_channel_id", "Honeypot channel", "channel"), ("autorole_id", "Join role ID", "text"), ("team_role_changes_enabled", "Log role changes", "toggle"), ("team_history_channel_id", "Team history channel", "channel")], "icon": "⛨"},
    {"id": "tickets", "title": "Tickets & support", "description": "Support setup and community channels", "fields": [
        ("tickets_enabled", "Tickets enabled", "toggle"), ("ticket_category_id", "Ticket category ID", "text"), ("ticket_support_role_id", "Ticket support role ID", "text"),
        ("support_ping_role_id", "Support ping role ID", "text"), ("support_hours", "Support hours", "textarea"),
        ("suggestion_channel_id", "Suggestions channel", "channel"), ("application_channel_id", "Applications channel", "channel"),
        ("giveaway_channel_id", "Giveaways channel", "channel"), ("feedback_channel_id", "Feedback channel", "channel")], "icon": "▤"},
    {"id": "verification", "title": "Verification", "description": "Member verification settings", "fields": [
        ("captcha_enabled", "Captcha enabled", "toggle"), ("captcha_channel_id", "Captcha channel", "channel"),
        ("verification_role_id", "Verified role ID", "text"), ("verification_message", "Verification message", "textarea")], "icon": "✓"},
    {"id": "voice", "title": "Voice & roles", "description": "Voice role and activity points", "fields": [
        ("voice_xp_enabled", "Voice XP enabled", "toggle"), ("voice_xp_per_minute", "XP per minute", "number"),
        ("voice_role_id", "Voice role ID", "text"), ("afk_channel_id", "AFK voice channel", "channel")], "icon": "♫"},
    {"id": "automation", "title": "Automation & backup", "description": "Backups and role mappings", "fields": [
        ("backup_enabled", "Backups enabled", "toggle"), ("backup_channel_id", "Backup channel", "channel"), ("backup_interval_hours", "Backup interval (hours)", "number"),
        ("stats_channel_id", "Statistics channel", "channel"), ("reaction_roles", "Reaction roles JSON", "textarea"), ("team_roles", "Team roles JSON", "textarea")], "icon": "⚙"},
]

app = Flask(__name__)
app.secret_key = SECRET_KEY or secrets.token_hex(32)
app.config.update(SESSION_TYPE="filesystem", SESSION_FILE_DIR=SESSION_DIR, SESSION_PERMANENT=True, SESSION_USE_SIGNER=True,
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=REDIRECT_URI.startswith("https://"),
                  PERMANENT_SESSION_LIFETIME=60 * 60 * 12)
Path(SESSION_DIR).mkdir(parents=True, exist_ok=True)
Session(app)


def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_db():
    with get_db_connection() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS guild_settings (guild_id TEXT PRIMARY KEY, mod_log_channel_id TEXT NOT NULL DEFAULT '', welcome_channel_id TEXT NOT NULL DEFAULT '', leave_channel_id TEXT NOT NULL DEFAULT '', welcome_message TEXT NOT NULL DEFAULT 'Willkommen {user} auf {server}!', leave_message TEXT NOT NULL DEFAULT '{user} hat den Server verlassen.', links_enabled INTEGER NOT NULL DEFAULT 0, spam_enabled INTEGER NOT NULL DEFAULT 0, spam_limit INTEGER NOT NULL DEFAULT 5, spam_window_seconds INTEGER NOT NULL DEFAULT 8)")
        conn.execute("CREATE TABLE IF NOT EXISTS guild_config (guild_id TEXT PRIMARY KEY, config_json TEXT NOT NULL DEFAULT '{}')")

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
        if guild.get("id") == guild_id and int(guild.get("permissions", "0")) & (0x8 | 0x20):
            return
    abort(403, "Du brauchst Administrator- oder Server verwalten-Berechtigung.")


def fetch_text_channels(guild_id):
    if not BOT_TOKEN:
        abort(503, "Die Bot-Verbindung ist nicht konfiguriert.")
    try:
        response = requests.get(f"{DISCORD_API}/guilds/{guild_id}/channels", headers={"Authorization": f"Bot {BOT_TOKEN}"}, timeout=10)
    except requests.RequestException:
        app.logger.exception("Discord channel request failed")
        abort(502, "Discord-Kanäle konnten gerade nicht geladen werden.")
    if response.status_code == 404:
        abort(404, "Bot nicht auf dem Server oder Server nicht gefunden.")
    if response.status_code in (401, 403):
        abort(502, "Discord hat die Bot-Verbindung abgelehnt. Bitte Bot-Token und Berechtigungen prüfen.")
    if not response.ok:
        abort(502, "Discord-Kanäle konnten gerade nicht geladen werden.")
    return [c for c in response.json() if c.get("type") in (0, 5)]


def bounded_int(value, name, minimum, maximum):
    try:
        value = int(value)
    except (TypeError, ValueError):
        abort(400, f"{name} muss eine Zahl sein.")
    if not minimum <= value <= maximum:
        abort(400, f"{name} muss zwischen {minimum} und {maximum} liegen.")
    return value


def get_config(guild_id):
    config = DEFAULTS.copy()
    with get_db_connection() as conn:
        row = conn.execute("SELECT config_json FROM guild_config WHERE guild_id=?", (guild_id,)).fetchone()
        if row:
            try:
                config.update(json.loads(row["config_json"]))
            except (TypeError, ValueError):
                app.logger.exception("Invalid guild config")
    return config


def parse_payload(payload):
    if not isinstance(payload, dict):
        abort(400, "JSON-Objekt erwartet.")
    result = DEFAULTS.copy()
    for key in BOOL_FIELDS:
        try:
            value = int(payload.get(key, result[key]))
        except (TypeError, ValueError):
            abort(400, f"{key} muss 0 oder 1 sein.")
        if value not in (0, 1):
            abort(400, f"{key} muss 0 oder 1 sein.")
        result[key] = value
    for key, (low, high) in INT_FIELDS.items():
        result[key] = bounded_int(payload.get(key, result[key]), key, low, high)
    for key, default in DEFAULTS.items():
        if key in BOOL_FIELDS or key in INT_FIELDS:
            continue
        value = payload.get(key, default)
        result[key] = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value or "")[:2000]
    return result


@app.route("/")
def index():
    return render_template_string(DASHBOARD_HTML, logged_in=bool(session.get("discord_id")), username=session.get("username", ""), field_groups=FIELD_GROUPS)

@app.route("/health")
def health_check():
    return jsonify({"ok": True})

@app.route("/api/auth-status")
def auth_status():
    return jsonify({"authenticated": bool(session.get("discord_id")), "username": session.get("username"),
                    "oauth_client_configured": bool(CLIENT_ID and CLIENT_SECRET), "secure_cookie": app.config["SESSION_COOKIE_SECURE"]})

@app.route("/login")
def login():
    if not CLIENT_ID or not CLIENT_SECRET:
        abort(500, "DISCORD_CLIENT_ID und DISCORD_CLIENT_SECRET müssen gesetzt sein.")
    state = secrets.token_urlsafe(32)
    session["oauth_state"] = state
    params = {"client_id": CLIENT_ID, "redirect_uri": REDIRECT_URI, "response_type": "code", "scope": "identify guilds", "state": state}
    return redirect(f"https://discord.com/oauth2/authorize?{urlencode(params)}")

@app.route("/callback")
def callback():
    if request.args.get("error"):
        return redirect(url_for("index", login_error="discord"))
    code, state = request.args.get("code"), request.args.get("state", "")
    expected = session.pop("oauth_state", "")
    if not code or not expected or not secrets.compare_digest(state, expected):
        return redirect(url_for("index", login_error="state"))
    try:
        token = requests.post(f"{DISCORD_API}/oauth2/token", data={"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET,
            "grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT_URI}, timeout=15)
        token.raise_for_status()
        headers = {"Authorization": f"Bearer {token.json()['access_token']}"}
        user = requests.get(f"{DISCORD_API}/users/@me", headers=headers, timeout=15)
        guilds = requests.get(f"{DISCORD_API}/users/@me/guilds", headers=headers, timeout=15)
        user.raise_for_status(); guilds.raise_for_status()
    except (requests.RequestException, KeyError, ValueError):
        app.logger.exception("Discord OAuth failed")
        return redirect(url_for("index", login_error="discord_api"))
    profile = user.json()
    session.clear(); session.permanent = True
    session["discord_id"] = profile["id"]
    session["username"] = profile.get("global_name") or profile.get("username", "Discord User")
    session["guilds"] = guilds.json()
    return redirect(url_for("index", login_success="1"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/api/guilds")
@require_login
def list_guilds():
    permitted = [g for g in session.get("guilds", []) if int(g.get("permissions", "0")) & (0x8 | 0x20)]
    ids = [g["id"] for g in permitted]
    saved = set()
    if ids:
        marks = ",".join("?" for _ in ids)
        with get_db_connection() as conn:
            saved = {r["guild_id"] for r in conn.execute(f"SELECT guild_id FROM guild_config WHERE guild_id IN ({marks})", ids).fetchall()}
    return jsonify({"guilds": [{"id": g["id"], "name": g.get("name", "Server"), "configured": g["id"] in saved} for g in permitted]})

@app.route("/api/guilds/<guild_id>/channels")
@require_login
def list_guild_channels(guild_id):
    manageable_guild(guild_id)
    return jsonify({"channels": [{"id": str(c["id"]), "name": c.get("name", "text-channel"), "type": c["type"]} for c in fetch_text_channels(guild_id)]})

@app.route("/api/guilds/<guild_id>/settings", methods=["GET", "POST"])
@require_login
def guild_settings(guild_id):
    manageable_guild(guild_id)
    with get_db_connection() as conn:
        if request.method == "POST":
            payload = request.get_json(silent=True)
            config = parse_payload(payload)
            selected = {str(payload.get(k, "")) for k in CHANNEL_FIELDS if payload.get(k)}
            if selected and not selected.issubset({str(c["id"]) for c in fetch_text_channels(guild_id)}):
                abort(400, "Bitte wähle nur Textkanäle dieses Servers aus.")
            conn.execute("INSERT INTO guild_config(guild_id,config_json) VALUES(?,?) ON CONFLICT(guild_id) DO UPDATE SET config_json=excluded.config_json",
                         (guild_id, json.dumps(config, ensure_ascii=False)))
            conn.commit()
    return jsonify({"settings": get_config(guild_id)})

DASHBOARD_HTML = """<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="theme-color" content="#10131c"><title>Nexora | Dashboard</title>
<style>
:root{color-scheme:dark;--bg:#10131c;--panel:#181c28;--panel2:#1d2230;--line:rgba(255,255,255,.075);--text:#f3f4f8;--muted:#9da5b7;--accent:#9b8cff;--accent2:#7162e8;--green:#58d6a4;--yellow:#f4c66a;--red:#ff858e;--radius:17px}
*{box-sizing:border-box}body{margin:0;min-height:100vh;background:radial-gradient(ellipse at 75% -10%,rgba(116,98,232,.16),transparent 38%),var(--bg);color:var(--text);font:14px Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}button,input,select,textarea{font:inherit}a{color:inherit;text-decoration:none}.layout{min-height:100vh;display:grid;grid-template-columns:245px minmax(0,1fr)}
.sidebar{height:100vh;position:sticky;top:0;padding:22px 15px;background:rgba(17,20,30,.88);border-right:1px solid var(--line);display:flex;flex-direction:column}.brand{display:flex;align-items:center;gap:11px;padding:3px 9px 23px;font-size:18px;font-weight:800}.brand-icon{width:36px;height:36px;display:grid;place-items:center;border-radius:12px;background:linear-gradient(145deg,#b39cff,#6252db);box-shadow:0 7px 22px #7564e53b}.server-card{display:flex;align-items:center;gap:10px;padding:10px;border:1px solid var(--line);border-radius:12px;background:#ffffff05;color:var(--muted);font-size:12px}.server-glyph{display:grid;place-items:center;width:30px;height:30px;background:#a08fff1c;color:#c5bbff;border-radius:9px}.nav-label{margin:22px 10px 8px;color:#777f91;text-transform:uppercase;letter-spacing:1.2px;font-size:10px;font-weight:800}.nav{display:grid;gap:4px}.nav button{width:100%;text-align:left;display:flex;align-items:center;gap:10px;padding:10px 11px;color:#aab1c1;background:transparent;border:0;border-radius:10px;cursor:pointer;font-size:12px}.nav button:hover,.nav button.active{background:linear-gradient(90deg,rgba(145,127,255,.19),rgba(145,127,255,.07));color:#fff}.nav-icon{width:19px;text-align:center;color:#b8adff}.sidebar-bottom{margin-top:auto;padding:12px;border:1px solid var(--line);border-radius:13px;background:linear-gradient(145deg,#201e34,#191c29);font-size:11px;color:var(--muted);line-height:1.5}.sidebar-bottom b{color:var(--text)}
.main{min-width:0;padding:0 34px 40px}.topbar{height:70px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line);gap:12px}.breadcrumb{font-size:12px;color:var(--muted)}.breadcrumb strong{color:#eef0f7;font-weight:600}.top-right{display:flex;align-items:center;gap:12px}.live{display:flex;align-items:center;gap:8px;padding:7px 10px;border:1px solid var(--line);border-radius:20px;background:#ffffff05;color:#c9d1df;font-size:11px}.live-dot{width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 10px var(--green)}.avatar{width:33px;height:33px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(145deg,#a796ff,#5d51d1);font-weight:750}.content{max-width:1180px;margin:auto}.page-head{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;padding:29px 0 20px}.eyebrow{color:var(--accent);font-size:10px;text-transform:uppercase;font-weight:800;letter-spacing:1.6px}h1{font-size:27px;margin:7px 0 5px;letter-spacing:-.8px}.subtitle{margin:0;color:var(--muted);font-size:12px}.button{display:inline-flex;align-items:center;justify-content:center;min-height:37px;padding:0 14px;border:1px solid transparent;border-radius:9px;background:linear-gradient(135deg,#9b8cff,#7060e6);color:#fff;font-size:12px;font-weight:700;cursor:pointer}.button.secondary{border-color:var(--line);background:#ffffff06;color:#d5d9e3}.overview-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:18px}.stat{display:flex;align-items:center;gap:12px;padding:14px 16px;border:1px solid var(--line);border-radius:13px;background:linear-gradient(145deg,#1b1f2c,#171b26)}.stat-icon{width:33px;height:33px;display:grid;place-items:center;border-radius:10px;background:#a08fff16;color:#b4a8ff}.stat-label{color:var(--muted);font-size:10px}.stat-value{margin-top:4px;font-size:15px;font-weight:750}.workspace{display:grid;grid-template-columns:minmax(0,1fr) 280px;gap:16px;align-items:start}.panel{padding:18px;border:1px solid var(--line);border-radius:var(--radius);background:linear-gradient(145deg,#1b1f2c,#171b26)}.panel-head{display:flex;justify-content:space-between;align-items:flex-start;gap:14px;margin-bottom:16px}.panel-title{margin:0;font-size:14px}.panel-desc{margin:5px 0 0;color:var(--muted);font-size:11px;line-height:1.5}.guild-select{width:min(270px,48%)}select,input,textarea{width:100%;min-height:38px;border:1px solid #ffffff14;border-radius:9px;background:#111520;color:#edf0f7;padding:8px 10px;outline:none;font-size:11px}textarea{min-height:70px;resize:vertical;line-height:1.45}select:focus,input:focus,textarea:focus{border-color:#9888ff99;box-shadow:0 0 0 3px #9888ff18}label{display:block;color:#c8ccda;font-weight:650;font-size:10px;margin-bottom:6px}.module-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:11px}.module-card{min-height:108px;padding:14px;text-align:left;border:1px solid var(--line);border-radius:13px;background:linear-gradient(145deg,#1e2332,#191d29);color:var(--text);cursor:pointer;transition:transform .15s,border-color .15s,background .15s}.module-card:hover{transform:translateY(-2px);border-color:#9b8cff66;background:linear-gradient(145deg,#24263a,#1a1e2c)}.module-top{display:flex;justify-content:space-between;align-items:center}.module-icon{width:31px;height:31px;border-radius:9px;display:grid;place-items:center;background:#a08fff16;color:#b6aaff;font-size:15px}.module-arrow{color:#828aa0}.module-card strong{display:block;margin-top:12px;font-size:12px}.module-card small{display:block;margin-top:4px;color:var(--muted);font-size:10px;line-height:1.4}.settings-view{display:none}.settings-view.active{display:block}.back-button{margin-bottom:14px;padding:0;border:0;background:transparent;color:#b9adff;cursor:pointer;font-size:11px}.fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.field.full{grid-column:1/-1}.field{min-width:0}.save-row{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:15px;padding-top:13px;border-top:1px solid var(--line)}#save-message,#guild-message{color:var(--muted);font-size:10px;min-height:15px}.status-line{display:flex;align-items:center;justify-content:space-between;padding:11px 0;border-bottom:1px solid var(--line);font-size:10px}.status-line:last-child{border:0}.status-value{display:flex;align-items:center;gap:7px;color:#cbd2de}.status-bullet{width:7px;height:7px;border-radius:50%;background:var(--green)}.status-bullet.warn{background:var(--yellow)}.status-bullet.bad{background:var(--red)}.side-panel{margin-top:14px}.help-list{display:grid;gap:12px}.help-item{display:flex;gap:10px;align-items:flex-start}.help-number{width:23px;height:23px;flex-shrink:0;display:grid;place-items:center;border-radius:8px;background:#a08fff16;color:#b6aaff;font-size:9px}.help-item strong{display:block;font-size:10px}.help-item span{display:block;margin-top:3px;color:var(--muted);font-size:9px;line-height:1.4}.toast{position:fixed;right:22px;bottom:22px;padding:11px 14px;border:1px solid var(--line);border-radius:11px;background:#222737;color:#f1f3f8;font-size:11px;opacity:0;transform:translateY(8px);transition:.2s}.toast.show{opacity:1;transform:translateY(0)}[hidden]{display:none!important}
@media(max-width:900px){.layout{grid-template-columns:1fr}.sidebar{height:auto;position:static;border-right:0;border-bottom:1px solid var(--line);padding:12px 16px}.brand{padding-bottom:10px}.sidebar .nav{display:flex;flex-wrap:wrap}.nav-label,.sidebar-bottom{display:none}.workspace{grid-template-columns:1fr}.overview-stats{grid-template-columns:1fr 1fr}.main{padding:0 18px 30px}}@media(max-width:560px){.main{padding:0 12px 24px}.page-head{align-items:flex-start;flex-direction:column}.guild-select{width:100%}.panel-head{flex-direction:column}.module-grid,.fields,.overview-stats{grid-template-columns:1fr}.module-card{min-height:90px}}
</style></head><body><div class="layout">
<aside class="sidebar"><a class="brand" href="{{ url_for('index') }}"><span class="brand-icon">N</span><span>Nexora</span></a>
<div class="server-card"><span class="server-glyph">▦</span><span id="sidebar-server">Select a server</span><span style="margin-left:auto">⌄</span></div>
<div class="nav-label">Workspace</div><nav class="nav" aria-label="Dashboard navigation"><button class="active" type="button" data-view="overview"><span class="nav-icon">◫</span> Overview</button><button type="button" data-view="modules"><span class="nav-icon">▦</span> Modules</button><button type="button" data-view="system"><span class="nav-icon">⚙</span> System status</button></nav>
<div class="sidebar-bottom"><b>Nexora Control Center</b><br>Server tools, organized in one place.</div></aside>
<main class="main"><header class="topbar"><div class="breadcrumb">Workspace <span aria-hidden="true">/</span> <strong id="crumb-title">Overview</strong></div><div class="top-right"><div class="live"><span class="live-dot"></span><span id="top-status">Checking connection</span></div>{% if logged_in %}<div class="avatar" title="{{ username }}">{{ username[:1]|upper }}</div>{% endif %}</div></header>
<div class="content"><section class="page-head"><div><div class="eyebrow">Nexora Control Center</div><h1 id="page-title">Dashboard</h1><p class="subtitle">Your server tools at a glance. Choose a module to configure it.</p></div>{% if logged_in %}<a class="button secondary" href="{{ url_for('logout') }}">Log out</a>{% else %}<a class="button" href="{{ url_for('login') }}">Login with Discord</a>{% endif %}</section>
<section class="overview-stats"><div class="stat"><span class="stat-icon">⌁</span><div><div class="stat-label">Discord connection</div><div id="stat-oauth" class="stat-value">Checking…</div></div></div><div class="stat"><span class="stat-icon">◉</span><div><div class="stat-label">Dashboard session</div><div id="stat-session" class="stat-value">Checking…</div></div></div><div class="stat"><span class="stat-icon">♧</span><div><div class="stat-label">Manageable servers</div><div id="stat-guild-count" class="stat-value">—</div></div></div></section>
<div class="workspace"><section class="panel"><div class="panel-head"><div><h2 class="panel-title" id="module-heading">Server modules</h2><p class="panel-desc" id="module-description">Pick a server, then open a module card to see its settings.</p></div><div class="guild-select"><select id="guild" aria-label="Choose a server"><option value="">Loading servers…</option></select></div></div><p id="guild-message">{% if logged_in %}Choose a server you can manage.{% else %}Sign in with Discord to configure a server.{% endif %}</p>
<div id="overview-view" class="overview-view"><div id="module-grid" class="module-grid">{% for group in field_groups %}<button class="module-card" type="button" data-module="{{ group.id }}"><span class="module-top"><span class="module-icon">{{ group.icon }}</span><span class="module-arrow">↗</span></span><strong>{{ group.title }}</strong><small>{{ group.description }}</small></button>{% endfor %}</div></div>
<div id="settings-view" class="settings-view"><button class="back-button" id="back-button" type="button">← All modules</button><form id="guild-settings" hidden>{% for group in field_groups %}<div class="module-settings" data-settings="{{ group.id }}" hidden><div class="fields">{% for key,label,kind in group.fields %}<div class="field {% if kind == 'textarea' %}full{% endif %}"><label for="{{ key }}">{{ label }}</label>{% if kind == 'channel' %}<select id="{{ key }}" name="{{ key }}"><option value="">Not set</option></select>{% elif kind == 'toggle' %}<select id="{{ key }}" name="{{ key }}"><option value="0">Disabled</option><option value="1">Enabled</option></select>{% elif kind == 'textarea' %}<textarea id="{{ key }}" name="{{ key }}"></textarea>{% elif kind == 'number' %}<input id="{{ key }}" name="{{ key }}" type="number">{% else %}<input id="{{ key }}" name="{{ key }}" type="text">{% endif %}</div>{% endfor %}</div><div class="save-row"><span id="save-message" role="status">Changes are applied after saving.</span><button class="button" type="submit">Save settings</button></div></div>{% endfor %}</form></div>
</section><aside><section class="panel" id="system-view"><div class="panel-head"><div><h2 class="panel-title">System status</h2><p class="panel-desc">Dashboard connection overview</p></div></div><div class="status-line"><span>Discord OAuth</span><span class="status-value"><i class="status-bullet" id="oauth-bullet"></i><span id="oauth-detail">Checking</span></span></div><div class="status-line"><span>Session</span><span class="status-value"><i class="status-bullet warn" id="session-bullet"></i><span id="session-detail">Checking</span></span></div><div class="status-line"><span>Server config</span><span class="status-value"><i class="status-bullet warn" id="guild-bullet"></i><span id="guild-detail">Waiting</span></span></div></section><section class="panel side-panel"><div class="panel-head"><div><h2 class="panel-title">Quick setup</h2><p class="panel-desc">Three steps to get started</p></div></div><div class="help-list"><div class="help-item"><span class="help-number">01</span><div><strong>Select your server</strong><span>You need Administrator or Manage Server permissions.</span></div></div><div class="help-item"><span class="help-number">02</span><div><strong>Choose a module</strong><span>Open a card to adjust that feature.</span></div></div><div class="help-item"><span class="help-number">03</span><div><strong>Save changes</strong><span>The bot reads saved settings from the shared database.</span></div></div></div></section></aside></div></div></main></div><div id="toast" class="toast" role="status" aria-live="polite"></div>
<script>
const channelFields={{ channel_fields|default([])|tojson }};
const moduleTitles={% for g in field_groups %}'{{ g.id }}':{{ g.title|tojson }},{% endfor %};
const moduleDescriptions={% for g in field_groups %}'{{ g.id }}':{{ g.description|tojson }},{% endfor %};
const toastBox=document.getElementById('toast');let toastTimer;
function toast(msg){toastBox.textContent=msg;toastBox.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>toastBox.classList.remove('show'),2800)}
async function api(url,opts={}){const r=await fetch(url,opts);let d={};try{d=await r.json()}catch{}if(!r.ok)throw Error(d.error||d.message||`HTTP ${r.status}`);return d}
function status(textId,dotId,text,state){document.getElementById(textId).textContent=text;document.getElementById(dotId).className='status-bullet'+(state==='ok'?'':` ${state}`)}
function showModule(id){document.getElementById('overview-view').style.display='none';document.getElementById('settings-view').classList.add('active');document.querySelectorAll('.module-settings').forEach(x=>x.hidden=x.dataset.settings!==id);document.getElementById('module-heading').textContent=moduleTitles[id]||'Module';document.getElementById('module-description').textContent=moduleDescriptions[id]||'';document.getElementById('page-title').textContent=moduleTitles[id]||'Module';document.getElementById('crumb-title').textContent=moduleTitles[id]||'Module'}
function showOverview(){document.getElementById('overview-view').style.display='block';document.getElementById('settings-view').classList.remove('active');document.querySelectorAll('.module-settings').forEach(x=>x.hidden=true);document.getElementById('module-heading').textContent='Server modules';document.getElementById('module-description').textContent='Pick a server, then open a module card to see its settings.';document.getElementById('page-title').textContent='Dashboard';document.getElementById('crumb-title').textContent='Overview'}
document.querySelectorAll('.module-card').forEach(card=>card.addEventListener('click',()=>{if(!document.getElementById('guild').value){toast('Choose a server first.');return}showModule(card.dataset.module)}));
document.getElementById('back-button').addEventListener('click',showOverview);
document.querySelectorAll('.nav button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.nav button').forEach(x=>x.classList.toggle('active',x===b));if(b.dataset.view==='modules'){showOverview();document.getElementById('settings').scrollIntoView({behavior:'smooth'})}else if(b.dataset.view==='overview'){showOverview();window.scrollTo({top:0,behavior:'smooth'})}else document.getElementById('system-view').scrollIntoView({behavior:'smooth'})}));
api('/api/auth-status').then(d=>{document.getElementById('top-status').textContent=d.authenticated?'Connected':'Not logged in';document.getElementById('stat-oauth').textContent=d.oauth_client_configured?'Connected':'Not configured';document.getElementById('stat-session').textContent=d.authenticated?'Active':'Inactive';status('oauth-detail','oauth-bullet',d.oauth_client_configured?'Connected':'Not configured',d.oauth_client_configured?'ok':'bad');status('session-detail','session-bullet',d.authenticated?'Logged in':'Not logged in',d.authenticated?'ok':'warn')}).catch(()=>{document.getElementById('top-status').textContent='Unavailable'});
const guildSelect=document.getElementById('guild');
{% if logged_in %}
api('/api/guilds').then(d=>{const gs=d.guilds||[];document.getElementById('stat-guild-count').textContent=gs.length;guildSelect.innerHTML='<option value="">Select a server…</option>';for(const g of gs){const o=document.createElement('option');o.value=g.id;o.textContent=g.name;guildSelect.appendChild(o)}if(!gs.length)document.getElementById('guild-message').textContent='No manageable servers found.'}).catch(e=>document.getElementById('guild-message').textContent=e.message);
guildSelect.addEventListener('change',async()=>{const id=guildSelect.value;document.getElementById('sidebar-server').textContent=guildSelect.selectedOptions[0]?.textContent||'Select a server';showOverview();if(!id)return;try{const [cs,ss]=await Promise.all([api(`/api/guilds/${encodeURIComponent(id)}/channels`),api(`/api/guilds/${encodeURIComponent(id)}/settings`)]);const channels=cs.channels||[],s=ss.settings||{};for(const key of channelFields){const el=document.getElementById(key);if(!el)continue;el.innerHTML='<option value="">Not set</option>';for(const c of channels){const o=document.createElement('option');o.value=c.id;o.textContent='# '+c.name;el.appendChild(o)}if(s[key]&&!channels.some(c=>c.id===String(s[key]))){const o=document.createElement('option');o.value=s[key];o.textContent='Saved channel (unavailable)';el.appendChild(o)}el.value=s[key]||''}for(const el of document.querySelectorAll('#guild-settings [name]'))if(!channelFields.includes(el.name))el.value=s[el.name]??'';document.getElementById('guild-message').textContent='Settings loaded. Choose a module card.';status('guild-detail','guild-bullet','Ready','ok')}catch(e){document.getElementById('guild-message').textContent='Could not load settings: '+e.message;status('guild-detail','guild-bullet','Load failed','bad')}});
document.getElementById('guild-settings').addEventListener('submit',async e=>{e.preventDefault();const id=guildSelect.value;if(!id)return;const panel=e.target.querySelector('.module-settings:not([hidden])');const payload=Object.fromEntries(new FormData(e.target).entries());for(const k of ['links_enabled','spam_enabled','raid_enabled','captcha_enabled','voice_xp_enabled','backup_enabled','team_role_changes_enabled','tickets_enabled'])payload[k]=Number(payload[k]||0);for(const k of ['spam_limit','spam_window_seconds','raid_join_count','raid_window_seconds','voice_xp_per_minute','backup_interval_hours'])payload[k]=Number(payload[k]||0);try{await api(`/api/guilds/${encodeURIComponent(id)}/settings`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});document.getElementById('save-message').textContent='Saved successfully.';toast('Settings saved.')}catch(err){document.getElementById('save-message').textContent='Save failed: '+err.message;toast('Could not save settings.')}});
{% endif %}
const params=new URLSearchParams(location.search);if(params.get('login_error'))toast('Discord login failed. Check OAuth settings.');if(params.get('login_success')){toast('Successfully signed in.');history.replaceState({},'',location.pathname)}
</script></body></html>"""

if __name__ == "__main__":
    from waitress import serve
    serve(app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))))
