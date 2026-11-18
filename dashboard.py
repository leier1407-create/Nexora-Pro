import json
import os
import secrets
import sqlite3
from functools import wraps
from pathlib import Path
from urllib.parse import urlencode
import urllib.request
import urllib.error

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
LEGACY_KEYS = set(DEFAULT_CONFIG) & {
    "mod_log_channel_id", "welcome_channel_id", "leave_channel_id", "welcome_message", "leave_message",
    "links_enabled", "spam_enabled", "spam_limit", "spam_window_seconds",
}
BOOL_FIELDS = {
    "links_enabled", "spam_enabled", "raid_enabled", "captcha_enabled", "voice_xp_enabled",
    "backup_enabled", "team_role_changes_enabled", "tickets_enabled",
}
INT_FIELDS = {
    "spam_limit": (2, 20), "spam_window_seconds": (1, 120), "raid_join_count": (2, 30),
    "raid_window_seconds": (5, 300), "voice_xp_per_minute": (1, 30), "backup_interval_hours": (1, 168),
}
CHANNEL_FIELDS = {
    "mod_log_channel_id", "welcome_channel_id", "leave_channel_id", "honeypot_channel_id",
    "captcha_channel_id", "afk_channel_id", "suggestion_channel_id", "application_channel_id",
    "giveaway_channel_id", "feedback_channel_id", "stats_channel_id", "backup_channel_id",
    "team_history_channel_id",
}
FIELD_GROUPS = [
    {"id": "welcome", "title": "Willkommen", "description": "Begrüßungen und Abschiedsnachrichten verwalten.", "icon": "♧", "fields": [
        ("welcome_channel_id", "Willkommenskanal", "channel"), ("leave_channel_id", "Abschiedskanal", "channel"),
        ("welcome_message", "Willkommensnachricht", "textarea"), ("leave_message", "Abschiedsnachricht", "textarea")]},
    {"id": "support", "title": "Support", "description": "Support-Kanäle und Hilfeeinstellungen.", "icon": "☏", "fields": [
        ("support_ping_role_id", "Support-Rollen-ID", "text"), ("support_hours", "Supportzeiten", "textarea"),
        ("feedback_channel_id", "Feedback-Kanal", "channel"), ("suggestion_channel_id", "Vorschlagskanal", "channel")]},
    {"id": "tickets", "title": "Tickets", "description": "Ticket-System und Teamzugriff konfigurieren.", "icon": "▤", "fields": [
        ("tickets_enabled", "Tickets aktiviert", "toggle"), ("ticket_category_id", "Ticket-Kategorie-ID", "text"),
        ("ticket_support_role_id", "Ticket-Support-Rollen-ID", "text")]},
    {"id": "moderation", "title": "Moderation", "description": "Filter, Spam-Schutz und Raid-Erkennung.", "icon": "⚒", "fields": [
        ("mod_log_channel_id", "Moderationslog-Kanal", "channel"), ("links_enabled", "Link-Filter", "toggle"),
        ("spam_enabled", "Spam-Filter", "toggle"), ("spam_limit", "Spam-Limit", "number"),
        ("spam_window_seconds", "Spam-Zeitfenster (Sek.)", "number"), ("raid_enabled", "Raid-Erkennung", "toggle"),
        ("raid_join_count", "Raid-Beitritte", "number"), ("raid_window_seconds", "Raid-Zeitfenster (Sek.)", "number"),
        ("honeypot_channel_id", "Honeypot-Kanal", "channel")]},
    {"id": "verification", "title": "Verifizierung", "description": "Rolle und Nachricht für neue Mitglieder.", "icon": "✓", "fields": [
        ("captcha_enabled", "Captcha aktiviert", "toggle"), ("captcha_channel_id", "Captcha-Kanal", "channel"),
        ("verification_role_id", "Verifizierungsrollen-ID", "text"), ("verification_message", "Verifizierungsnachricht", "textarea")]},
    {"id": "private", "title": "Private Kanäle", "description": "Rollen und Kanäle für private Bereiche.", "icon": "▣", "fields": [
        ("autorole_id", "Auto-Rollen-ID", "text"), ("team_roles", "Teamrollen (JSON)", "textarea"),
        ("team_role_changes_enabled", "Rollenänderungen protokollieren", "toggle"), ("team_history_channel_id", "Team-Änderungslog", "channel")]},
    {"id": "stats", "title": "Server-Statistiken", "description": "Statistik- und AFK-Kanäle auswählen.", "icon": "▥", "fields": [
        ("stats_channel_id", "Statistik-Kanal", "channel"), ("afk_channel_id", "AFK-Kanal", "channel")]},
    {"id": "rewards", "title": "Belohnungen", "description": "Voice-XP und Reaktionsrollen einrichten.", "icon": "✧", "fields": [
        ("voice_xp_enabled", "Voice-XP aktiviert", "toggle"), ("voice_xp_per_minute", "XP pro Minute", "number"),
        ("voice_role_id", "Voice-Rollen-ID", "text"), ("reaction_roles", "Reaktionsrollen (JSON)", "textarea")]},
    {"id": "news", "title": "Neuigkeiten", "description": "Ankündigungs- und Community-Kanäle.", "icon": "▧", "fields": [
        ("application_channel_id", "Bewerbungskanal", "channel"), ("giveaway_channel_id", "Giveaway-Kanal", "channel")]},
    {"id": "backup", "title": "Backups", "description": "Backup-Kanal und Sicherungsintervall.", "icon": "◷", "fields": [
        ("backup_enabled", "Backups aktiviert", "toggle"), ("backup_channel_id", "Backup-Kanal", "channel"),
        ("backup_interval_hours", "Intervall (Stunden)", "number")]},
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
server_session = Session()
server_session.init_app(app)


def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_db():
    with get_db_connection() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS guild_settings (
            guild_id TEXT PRIMARY KEY, mod_log_channel_id TEXT NOT NULL DEFAULT '',
            welcome_channel_id TEXT NOT NULL DEFAULT '', leave_channel_id TEXT NOT NULL DEFAULT '',
            welcome_message TEXT NOT NULL DEFAULT 'Willkommen {user} auf {server}!',
            leave_message TEXT NOT NULL DEFAULT '{user} hat den Server verlassen.',
            links_enabled INTEGER NOT NULL DEFAULT 0, spam_enabled INTEGER NOT NULL DEFAULT 0,
            spam_limit INTEGER NOT NULL DEFAULT 5, spam_window_seconds INTEGER NOT NULL DEFAULT 8)""")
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
    token = os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN")
    if not token:
        print("Fehler: Kein Bot-Token in den Umgebungsvariablen gefunden!")
        return []
        
    url = f"https://discord.com/api/v10/guilds/{guild_id}/channels"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bot {token}",
            "User-Agent": "DiscordBot (https://discord.com, 10)"
        }
    )
    
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            if response.status == 200:
                data = json.loads(response.read().decode())
                return [{"id": str(c["id"]), "name": c["name"], "type": c["type"]} for c in data if c.get("type") == 0]
    except urllib.error.HTTPError as e:
        print(f"Discord API HTTP-Fehler beim Laden der Kanäle: {e.code} - {e.reason}")
    except Exception as e:
        print(f"Exception beim Abrufen der Kanäle: {e}")
        
    return []


def bounded_int(value, name, minimum, maximum):
    try:
        number = int(value)
    except (TypeError, ValueError):
        abort(400, f"{name} muss eine Zahl sein.")
    if not minimum <= number <= maximum:
        abort(400, f"{name} muss zwischen {minimum} und {maximum} liegen.")
    return number


def get_config(guild_id):
    config = DEFAULT_CONFIG.copy()
    with get_db_connection() as conn:
        legacy = conn.execute("SELECT * FROM guild_settings WHERE guild_id=?", (guild_id,)).fetchone()
        if legacy:
            for key in LEGACY_KEYS:
                if key in legacy.keys():
                    config[key] = legacy[key]
        row = conn.execute("SELECT config_json FROM guild_config WHERE guild_id=?", (guild_id,)).fetchone()
        if row:
            try:
                saved = json.loads(row["config_json"])
                if isinstance(saved, dict):
                    config.update(saved)
            except (TypeError, ValueError):
                app.logger.exception("Invalid guild config")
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
    for key, (low, high) in INT_FIELDS.items():
        result[key] = bounded_int(payload.get(key, result[key]), key, low, high)
    for key, default in DEFAULT_CONFIG.items():
        if key in BOOL_FIELDS or key in INT_FIELDS:
            continue
        value = payload.get(key, default)
        result[key] = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value or "")[:2000]
    return result


@app.route("/")
def index():
    return render_template_string(DASHBOARD_HTML, logged_in=bool(session.get("discord_id")), username=session.get("username", ""), field_groups=FIELD_GROUPS, field_groups_json=json.dumps(FIELD_GROUPS))

@app.route("/health")
def health_check():
    return jsonify({"ok": True})

@app.route("/api/auth-status")
def auth_status():
    return jsonify({"authenticated": bool(session.get("discord_id")), "username": session.get("username"), "oauth_client_configured": bool(CLIENT_ID and CLIENT_SECRET), "secure_cookie": app.config["SESSION_COOKIE_SECURE"]})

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
        token_response = requests.post(f"{DISCORD_API}/oauth2/token", data={"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET, "grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT_URI}, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=15)
        token_response.raise_for_status()
        headers = {"Authorization": f"Bearer {token_response.json()['access_token']}"}
        user_response = requests.get(f"{DISCORD_API}/users/@me", headers=headers, timeout=15)
        guild_response = requests.get(f"{DISCORD_API}/users/@me/guilds", headers=headers, timeout=15)
        user_response.raise_for_status()
        guild_response.raise_for_status()
    except (requests.RequestException, KeyError, ValueError):
        app.logger.exception("Discord OAuth failed")
        return redirect(url_for("index", login_error="discord_api"))
    user = user_response.json()
    session.clear()
    session.permanent = True
    session["discord_id"] = user["id"]
    session["username"] = user.get("global_name") or user.get("username", "Discord User")
    session["avatar"] = user.get("avatar")
    session["guilds"] = guild_response.json()
    return redirect(url_for("index", login_success="1"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/api/guilds")
@require_login
def list_guilds():
    guilds = [g for g in session.get("guilds", []) if int(g.get("permissions", "0")) & (0x8 | 0x20)]
    ids = [g["id"] for g in guilds]
    configured = set()
    if ids:
        marks = ",".join("?" for _ in ids)
        with get_db_connection() as conn:
            configured = {r["guild_id"] for r in conn.execute(f"SELECT guild_id FROM guild_config WHERE guild_id IN ({marks})", ids).fetchall()}
    return jsonify({"guilds": [{"id": g["id"], "name": g.get("name", "Unbenannter Server"), "icon": g.get("icon"), "configured": g["id"] in configured} for g in guilds]})

@app.route('/api/guilds/<guild_id>/channels')
@app.route('/api/channels/<guild_id>')
@app.route('/api/channels')
def api_guild_channels(guild_id=None):
    if not guild_id or guild_id == "undefined":
        guild_id = request.args.get('guild_id') or "1571211524524081252"
        
    token = os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN")
    if not token:
        return {"channels": []}
    
    url = f"https://discord.com/api/v10/guilds/{guild_id}/channels"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bot {token}",
            "User-Agent": "DiscordBot (https://discord.com, 10)"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            if response.status == 200:
                data = json.loads(response.read().decode())
                channels = [{"id": str(c["id"]), "name": c["name"]} for c in data if c.get("type") == 0]
                return {"channels": channels}
    except Exception as e:
        print(f"Fehler beim Laden der Kanäle: {e}")
        
    return {"channels": []}

@app.route("/api/guilds/<guild_id>/settings", methods=["GET", "POST"])
@require_login
def guild_guild_settings(guild_id):
    manageable_guild(guild_id)
    if request.method == "POST":
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            abort(400, "JSON-Objekt erwartet.")
        selected = {str(payload.get(k, "")) for k in CHANNEL_FIELDS if payload.get(k)}
        allowed = {str(c["id"]) for c in fetch_text_channels(guild_id)}
        selected = {s for s in selected if s}
        if selected and not selected.issubset(allowed):
            abort(400, "Bitte wähle nur Textkanäle dieses Servers aus.")
        
        config = parse_payload(payload)
        
        with get_db_connection() as conn:
            conn.execute(
                """INSERT INTO guild_config(guild_id, config_json) 
                   VALUES(?, ?) 
                   ON CONFLICT(guild_id) DO UPDATE SET config_json=excluded.config_json""",
                (guild_id, json.dumps(config, ensure_ascii=False))
            )
            conn.commit()
            
    return jsonify({"settings": get_config(guild_id)})

DASHBOARD_HTML = """<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#10131c"><title>Nexora | Dashboard</title>
<style>
:root{color-scheme:dark;--bg:#10131c;--panel:#181c28;--panel2:#1d2230;--line:rgba(255,255,255,.075);--text:#f3f4f8;--muted:#9da5b7;--accent:#9b8cff;--accent2:#7162e8;--green:#58d6a4;--yellow:#f4c66a;--red:#ff858e;--radius:18px}*{box-sizing:border-box}body{margin:0;min-height:100vh;background:radial-gradient(ellipse at 75% -10%,rgba(116,98,232,.16),transparent 38%),var(--bg);color:var(--text);font:14px Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}button,input,select,textarea{font:inherit}a{color:inherit;text-decoration:none}[hidden]{display:none!important}.layout{display:grid;grid-template-columns:250px minmax(0,1fr);min-height:100vh}.sidebar{position:sticky;top:0;height:100vh;padding:18px 14px;border-right:1px solid var(--line);background:rgba(15,17,25,.96);display:flex;flex-direction:column}.brand{display:flex;align-items:center;gap:12px;padding:8px 10px 20px;font-size:19px;font-weight:800}.brand-mark{width:36px;height:36px;display:grid;place-items:center;border-radius:12px;background:linear-gradient(145deg,#b39cff,#6252db);font-weight:900;box-shadow:0 7px 22px #7564e53b}.server-control{position:relative;margin:0 5px 16px}.server-toggle{width:100%;display:flex;align-items:center;gap:10px;padding:10px;border:1px solid var(--line);border-radius:11px;background:transparent;color:var(--text);cursor:pointer;text-align:left}.server-toggle:hover{background:#ffffff07}.server-symbol{width:29px;height:29px;display:grid;place-items:center;border-radius:8px;background:#a08fff19;color:#c1b6ff}.server-meta{min-width:0;flex:1}.server-meta small{display:block;color:var(--muted);font-size:9px}.server-meta strong{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:11px}.chevron{color:var(--muted);transition:transform .15s}.server-control.open .chevron{transform:rotate(180deg)}.server-menu{position:absolute;z-index:5;top:calc(100% + 6px);left:0;right:0;max-height:300px;overflow:auto;padding:5px;border:1px solid var(--line);border-radius:12px;background:#171b28;box-shadow:0 18px 38px #0008}.server-option{width:100%;display:flex;align-items:center;gap:9px;padding:8px;border:0;border-radius:8px;background:transparent;color:var(--text);text-align:left;cursor:pointer;font-size:11px}.server-option:hover,.server-option.selected{background:#9b8cff20}.server-option img,.server-option .guild-fallback{width:27px;height:27px;border-radius:50%;object-fit:cover}.guild-fallback{display:grid;place-items:center;background:#292b38;color:#b9adff;font-size:10px;font-weight:800}.nav-label{margin:12px 10px 9px;color:#777f91;text-transform:uppercase;letter-spacing:1.2px;font-size:10px;font-weight:800}.nav{display:grid;gap:4px}.nav-btn{width:100%;display:flex;align-items:center;gap:11px;padding:11px 12px;border:0;border-radius:10px;background:transparent;color:#929bad;cursor:pointer;text-align:left;font-size:13px;font-weight:650}.nav-btn:hover,.nav-btn.active{background:linear-gradient(90deg,rgba(145,127,255,.17),rgba(145,127,255,.06));color:#fff}.nav-icon{width:20px;text-align:center;color:#8a91a3;font-size:15px}.nav-btn.active .nav-icon{color:#8f82ff}.sidebar-spacer{flex:1}.sidebar-links{display:grid;gap:2px;margin-bottom:12px}.sidebar-links a{padding:9px 10px;color:#7f8798;font-size:11px}.sidebar-links a:hover{color:#d9dced}.profile{display:flex;align-items:center;gap:10px;border-top:1px solid var(--line);padding:14px 9px 4px;color:#eef0f7}.profile-avatar{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(145deg,#a796ff,#5d51d1);font-weight:800}.profile-name{font-size:12px;font-weight:700;overflow:hidden;text-overflow:ellipsis}.main{min-width:0;padding:0 34px 42px}.topbar{height:70px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line);gap:14px}.breadcrumb{font-size:12px;color:var(--muted)}.breadcrumb strong{color:#eef0f7;font-weight:600}.top-right{display:flex;align-items:center;gap:14px}.live{display:flex;align-items:center;gap:8px;padding:7px 10px;border:1px solid var(--line);border-radius:20px;background:#ffffff05;color:#c9d1df;font-size:11px}.live-dot{width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 10px var(--green)}.avatar{width:33px;height:33px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(145deg,#a796ff,#5d51d1);font-weight:750}.content{max-width:1220px;margin:0 auto}.page-head{display:flex;align-items:flex-end;justify-content:space-between;gap:18px;padding:30px 0 22px}.eyebrow{color:var(--accent);font-size:10px;text-transform:uppercase;font-weight:800;letter-spacing:1.6px}h1{font-size:29px;margin:8px 0 5px;letter-spacing:-.8px}.subtitle{margin:0;color:var(--muted);font-size:13px}.button{display:inline-flex;align-items:center;justify-content:center;min-height:38px;padding:0 15px;border:1px solid transparent;border-radius:10px;background:linear-gradient(135deg,#9b8cff,#7060e6);color:#fff;font-size:12px;font-weight:700;cursor:pointer}.button.secondary{border-color:var(--line);background:#ffffff06;color:#d5d9e3}.stat-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:13px;margin-bottom:17px}.stat{display:flex;align-items:center;gap:12px;padding:14px 16px;border:1px solid var(--line);border-radius:15px;background:linear-gradient(145deg,#1b1f2c,#171b26)}.stat-icon{width:33px;height:33px;display:grid;place-items:center;border-radius:10px;background:#a08fff16;color:#b4a8ff}.stat-label{color:var(--muted);font-size:10px}.stat-value{margin-top:3px;font-size:15px;font-weight:800}.panel{padding:19px;border:1px solid var(--line);border-radius:var(--radius);background:linear-gradient(145deg,#1b1f2c,#171b26)}.panel-head{display:flex;align-items:flex-start;justify-content:space-between;gap:14px;margin-bottom:16px}.panel-title{margin:0;font-size:15px}.panel-desc{margin:5px 0 0;color:var(--muted);font-size:11px;line-height:1.5}.guild-count{color:var(--muted);font-size:11px}.guild-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.guild-card{position:relative;min-height:190px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:15px;padding:18px;border:1px solid #ffffff18;border-radius:15px;background:linear-gradient(145deg,#101117,#090a0d);cursor:pointer;transition:transform .16s,border-color .16s,background .16s}.guild-card:hover{transform:translateY(-3px);border-color:#9b8cff80;background:linear-gradient(145deg,#191827,#0b0c11)}.guild-card img,.guild-avatar{width:64px;height:64px;border-radius:50%;object-fit:cover}.guild-avatar{display:grid;place-items:center;background:#25242c;border:1px solid #ffffff14;color:#c9c4d9;font-size:19px;font-weight:750}.guild-name{max-width:100%;padding:8px 13px;border-radius:9px;background:#24232b;color:#f2f1f5;text-align:center;overflow-wrap:anywhere;font-weight:650;font-size:13px}.guild-status{position:absolute;top:12px;right:12px;padding:4px 7px;border-radius:999px;background:#58d6a420;color:#81e6bf;font-size:9px}.guild-placeholder{min-height:190px;display:grid;place-items:center;border:1px dashed #ffffff25;border-radius:15px;color:var(--muted);font-size:12px}.module-view{display:none}.module-view.active{display:block}.module-list{display:grid;gap:3px}.module-btn{display:flex;align-items:center;gap:11px;width:100%;padding:10px 11px;border:0;border-radius:9px;background:transparent;color:#9098a9;text-align:left;cursor:pointer;font-size:12px;font-weight:650}.module-btn:hover,.module-btn.active{background:#ffffff08;color:#fff}.module-btn.active .nav-icon{color:#a397ff}.back-link{display:inline-flex;margin:0 0 15px;padding:0;border:0;background:transparent;color:#b9adff;cursor:pointer;font-size:11px}.settings-columns{display:grid;grid-template-columns:minmax(0,1fr) 260px;gap:15px;align-items:start}.fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}.field.full{grid-column:1/-1}.field label{display:block;margin:0 0 6px;color:#c8ccda;font-weight:650;font-size:10px}.field input,.field select,.field textarea{width:100%;min-height:39px;border:1px solid #ffffff12;border-radius:9px;background:#111520;color:#edf0f7;padding:9px 11px;outline:none;font-size:12px}.field textarea{min-height:75px;resize:vertical}.field input:focus,.field select:focus,.field textarea:focus{border-color:#9888ff99;box-shadow:0 0 0 3px #9888ff18}.save-row{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:18px;padding-top:15px;border-top:1px solid var(--line)}#save-message,#guild-message{min-height:16px;color:var(--muted);font-size:11px}.status-line{display:flex;align-items:center;justify-content:space-between;padding:11px 0;border-bottom:1px solid var(--line);font-size:11px}.status-line:last-child{border:0}.status-value{display:flex;align-items:center;gap:7px;color:#cbd2de}.status-bullet{width:7px;height:7px;border-radius:50%;background:var(--green)}.status-bullet.warn{background:var(--yellow)}.status-bullet.bad{background:var(--red)}.toast{position:fixed;right:22px;bottom:22px;max-width:min(360px,calc(100vw - 32px));padding:12px 15px;border:1px solid var(--line);border-radius:11px;background:#222737;color:#f1f3f8;font-size:11px;opacity:0;transform:translateY(8px);transition:.2s}.toast.show{opacity:1;transform:translateY(0)}@media(max-width:1050px){.guild-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.settings-columns{grid-template-columns:1fr}}@media(max-width:760px){.layout{grid-template-columns:1fr}.sidebar{position:static;height:auto;border-right:0;border-bottom:1px solid var(--line);padding:10px 14px}.brand{padding-bottom:10px}.sidebar-spacer,.sidebar-links{display:none}.nav-label{margin-top:10px}.module-list{display:flex;flex-wrap:wrap}.module-btn{width:auto}.main{padding:0 18px 30px}.stat-grid{grid-template-columns:1fr 1fr}}@media(max-width:540px){.main{padding:0 12px 25px}.guild-grid,.fields,.stat-grid{grid-template-columns:1fr}.guild-card,.guild-placeholder{min-height:150px}.page-head{align-items:flex-start;flex-direction:column}.save-row{align-items:flex-start;flex-direction:column}}
</style></head>
<body>
<div class="layout">
  <aside class="sidebar">
    <a class="brand" href="{{ url_for('index') }}"><span class="brand-mark">N</span><span>Nexora</span></a>
    <div class="server-control" id="server-control">
      <button class="server-toggle" id="server-toggle" type="button" aria-expanded="false">
        <span class="server-symbol">◎</span><span class="server-meta"><small>SERVER WÄHLEN</small><strong id="selected-server-label">Server auswählen</strong></span><span class="chevron">⌄</span>
      </button>
      <div class="server-menu" id="server-menu" hidden></div>
    </div>
    <div class="nav-label" id="nav-label">Dashboard</div>
    <nav class="nav" id="main-nav">
      <button class="nav-btn active" type="button" data-page="dashboard"><span class="nav-icon">▦</span>Dashboard</button>
      <button class="nav-btn" type="button" data-page="servers"><span class="nav-icon">◎</span>Server wählen</button>
    </nav>
    <div class="sidebar-spacer"></div>
    <div class="sidebar-links"><a href="#">♧ &nbsp; Impressum</a><a href="#">◈ &nbsp; Datenschutz</a><a href="#">◉ &nbsp; Support-Discord</a><a href="#">▤ &nbsp; Dokumentation</a></div>
    <div class="profile"><div class="profile-avatar" id="profile-avatar">{% if logged_in %}{{ username[:1]|upper }}{% else %}N{% endif %}</div><div class="profile-name">{% if logged_in %}{{ username }}{% else %}<a href="{{ url_for('login') }}">Mit Discord anmelden</a>{% endif %}</div></div>
  </aside>

  <main class="main">
    <header class="topbar"><div class="breadcrumb">Workspace <span aria-hidden="true">/</span> <strong id="breadcrumb-title">Dashboard</strong></div><div class="top-right"><div class="live"><span class="live-dot"></span><span id="top-status">Verbindung wird geprüft</span></div>{% if logged_in %}<div class="avatar" title="{{ username }}">{{ username[:1]|upper }}</div>{% endif %}</div></header>
    <div class="content">
      <section class="page-head"><div><div class="eyebrow">Nexora Control Center</div><h1 id="page-title">Guten Tag, {{ username if logged_in else 'willkommen' }}.</h1><p class="subtitle" id="page-subtitle">Wähle einen Server, um seine Module zu verwalten.</p></div>{% if logged_in %}<a class="button secondary" href="{{ url_for('logout') }}">Abmelden</a>{% else %}<a class="button" href="{{ url_for('login') }}">Mit Discord anmelden</a>{% endif %}</section>
      <section class="stat-grid" id="stat-grid"><div class="stat"><span class="stat-icon">⌁</span><div><div class="stat-label">Discord OAuth</div><div id="stat-oauth" class="stat-value">Prüfung…</div></div></div><div class="stat"><span class="stat-icon">◉</span><div><div class="stat-label">Sitzung</div><div id="stat-session" class="stat-value">Prüfung…</div></div></div><div class="stat"><span class="stat-icon">♧</span><div><div class="stat-label">Verwaltbare Server</div><div id="stat-guild-count" class="stat-value">—</div></div></div></section>

      <section class="panel" id="servers-panel"><div class="panel-head"><div><h2 class="panel-title">Deine Server</h2><p class="panel-desc">Wähle einen Discord-Server aus und verwalte seine Nexora-Module.</p></div><span class="guild-count" id="guild-count-label"></span></div><p id="guild-message">{% if logged_in %}Server werden geladen…{% else %}Melde dich mit Discord an, um Server auszuwählen.{% endif %}</p><div class="guild-grid" id="guild-grid"></div></section>

      <section class="module-view" id="module-view"><button class="back-link" id="back-servers" type="button">← Zurück zur Serverauswahl</button><div class="settings-columns"><section class="panel"><div class="panel-head"><div><h2 class="panel-title" id="module-title">Modul</h2><p class="panel-desc" id="module-description">Einstellungen für diesen Server.</p></div></div><div id="module-nav-view"><div class="module-list" id="module-list"></div></div><div id="settings-form-wrap" hidden><button class="back-link" id="back-modules" type="button">← Alle Module</button><form id="guild-settings" hidden>{% for group in field_groups %}<section class="module-fields" data-module="{{ group['id'] }}" hidden><div class="fields">{% for key,label,kind in group['fields'] %}<div class="field {% if kind == 'textarea' %}full{% endif %}"><label for="{{ key }}">{{ label }}</label>{% if kind == 'channel' %}<select id="{{ key }}" name="{{ key }}"><option value="">Nicht festgelegt</option></select>{% elif kind == 'toggle' %}<select id="{{ key }}" name="{{ key }}"><option value="0">Deaktiviert</option><option value="1">Aktiviert</option></select>{% elif kind == 'textarea' %}<textarea id="{{ key }}" name="{{ key }}"></textarea>{% elif kind == 'number' %}<input id="{{ key }}" name="{{ key }}" type="number">{% else %}<input id="{{ key }}" name="{{ key }}" type="text">{% endif %}</div>{% endfor %}</div></section>{% endfor %}<div class="save-row"><span id="save-message" role="status">Änderungen werden erst nach dem Speichern übernommen.</span><button class="button" type="submit">Einstellungen speichern</button></div></form></div></section><aside><section class="panel"><div class="panel-head"><div><h2 class="panel-title">Systemstatus</h2><p class="panel-desc">Verbindung und Serverkonfiguration</p></div></div><div class="status-line"><span>Discord OAuth</span><span class="status-value"><i class="status-bullet" id="oauth-bullet"></i><span id="oauth-detail">Prüfung</span></span></div><div class="status-line"><span>Dashboard-Sitzung</span><span class="status-value"><i class="status-bullet warn" id="session-bullet"></i><span id="session-detail">Prüfung</span></span></div><div class="status-line"><span>Serverkonfiguration</span><span class="status-value"><i class="status-bullet warn" id="guild-bullet"></i><span id="guild-detail">Wartet</span></span></div></section></aside></div></section>
    </div>
  </main>
</div><div class="toast" id="toast" role="status" aria-live="polite"></div>
<script>
const FIELD_GROUPS={{ field_groups_json|safe }};
const DEFAULT_CHANNEL_FIELDS=['mod_log_channel_id','welcome_channel_id','leave_channel_id','honeypot_channel_id','captcha_channel_id','afk_channel_id','suggestion_channel_id','application_channel_id','giveaway_channel_id','feedback_channel_id','stats_channel_id','backup_channel_id','team_history_channel_id'];
const toastEl=document.getElementById('toast');let toastTimer;let guilds=[];let selectedGuild=null;let currentModule=null;
function toast(msg){toastEl.textContent=msg;toastEl.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>toastEl.classList.remove('show'),2800)}
function status(textId,dotId,text,state='ok'){document.getElementById(textId).textContent=text;document.getElementById(dotId).className='status-bullet'+(state==='ok'?'':` ${state}`)}
async function api(url,options={}){const response=await fetch(url,options);let data={};try{data=await response.json()}catch{}if(!response.ok)throw Error(data.error||data.message||`HTTP ${response.status}`);return data}
function iconUrl(g){return g.icon?`https://cdn.discordapp.com/icons/${g.id}/${g.icon}.png?size=128`:null}
function avatarNode(g){const src=iconUrl(g);if(src){const img=document.createElement('img');img.src=src;img.alt='';img.onerror=()=>{const f=document.createElement('div');f.className='guild-avatar';f.textContent=(g.name||'?').slice(0,2).toUpperCase();img.replaceWith(f)};return img}const fallback=document.createElement('div');fallback.className='guild-avatar';fallback.textContent=(g.name||'?').slice(0,2).toUpperCase();return fallback}
function closeServerMenu(){document.getElementById('server-control').classList.remove('open');document.getElementById('server-menu').hidden=true;document.getElementById('server-toggle').setAttribute('aria-expanded','false')}
function openServerMenu(){const menu=document.getElementById('server-menu');menu.hidden=!menu.hidden;document.getElementById('server-control').classList.toggle('open',!menu.hidden);document.getElementById('server-toggle').setAttribute('aria-expanded',String(!menu.hidden))}
function setView(view){document.getElementById('servers-panel').hidden=view!=='servers';document.getElementById('module-view').classList.toggle('active',view==='modules');document.getElementById('stat-grid').hidden=view==='modules';document.querySelectorAll('.nav-btn').forEach(b=>b.classList.toggle('active',b.dataset.page===view||view==='modules'&&b.dataset.page==='dashboard'));}
function chooseGuild(g){selectedGuild=g;currentModule=null;document.getElementById('selected-server-label').textContent=g.name;document.getElementById('page-title').textContent=g.name;document.getElementById('page-subtitle').textContent='Wähle links ein Modul aus, das du konfigurieren möchtest.';document.getElementById('breadcrumb-title').textContent=g.name;closeServerMenu();renderModuleNav();setView('modules');loadSettings(g.id)}
function renderGuildChoices(){const grid=document.getElementById('guild-grid');const menu=document.getElementById('server-menu');grid.replaceChildren();menu.replaceChildren();document.getElementById('guild-count-label').textContent=`${guilds.length} Server`;
 if(!guilds.length){const empty=document.createElement('div');empty.className='guild-placeholder';empty.textContent='Keine Server mit den erforderlichen Berechtigungen gefunden.';grid.append(empty);return}
 for(const g of guilds){const card=document.createElement('button');card.type='button';card.className='guild-card';card.append(avatarNode(g));const name=document.createElement('span');name.className='guild-name';name.textContent=g.name;card.append(name);if(g.configured){const badge=document.createElement('span');badge.className='guild-status';badge.textContent='Eingerichtet';card.append(badge)}card.addEventListener('click',()=>chooseGuild(g));grid.append(card);
 const option=document.createElement('button');option.type='button';option.className='server-option';option.append(avatarNode(g));const label=document.createElement('span');label.textContent=g.name;option.append(label);option.addEventListener('click',()=>chooseGuild(g));menu.append(option)} }
function renderModuleNav(){const nav=document.getElementById('module-list');nav.replaceChildren();for(const group of FIELD_GROUPS){const b=document.createElement('button');b.type='button';b.className='module-btn';b.dataset.module=group.id;const icon=document.createElement('span');icon.className='nav-icon';icon.textContent=group.icon;const title=document.createElement('span');title.textContent=group.title;b.append(icon,title);b.addEventListener('click',()=>openModule(group.id));nav.append(b)}}
function openModule(id){currentModule=id;const group=FIELD_GROUPS.find(g=>g.id===id);if(!group)return;document.getElementById('module-nav-view').hidden=true;document.getElementById('settings-form-wrap').hidden=false;document.getElementById('guild-settings').hidden=false;document.querySelectorAll('.module-fields').forEach(s=>s.hidden=s.dataset.module!==id);document.querySelectorAll('.module-btn').forEach(b=>b.classList.toggle('active',b.dataset.module===id));document.getElementById('module-title').textContent=group.title;document.getElementById('module-description').textContent=group.description;document.getElementById('breadcrumb-title').textContent=group.title;document.getElementById('page-title').textContent=group.title}
function backToModuleNav(){currentModule=null;document.getElementById('module-nav-view').hidden=false;document.getElementById('settings-form-wrap').hidden=true;document.querySelectorAll('.module-btn').forEach(b=>b.classList.remove('active'));document.getElementById('module-title').textContent='Module';document.getElementById('module-description').textContent='Wähle ein Modul aus der Seitenleiste.'}
function showServers(){selectedGuild=null;currentModule=null;document.getElementById('selected-server-label').textContent='Server auswählen';document.getElementById('page-title').textContent='Guten Tag, {{ username if logged_in else "willkommen" }}.';document.getElementById('page-subtitle').textContent=`Du verwaltest ${guilds.length} Server`;document.getElementById('breadcrumb-title').textContent='Dashboard';setView('servers')}
async function loadAuth(){try{const d=await api('/api/auth-status');document.getElementById('top-status').textContent=d.authenticated?'Verbunden':'Nicht angemeldet';document.getElementById('stat-oauth').textContent=d.oauth_client_configured?'Verbunden':'Nicht eingerichtet';document.getElementById('stat-session').textContent=d.authenticated?'Aktiv':'Inaktiv';status('oauth-detail','oauth-bullet',d.oauth_client_configured?'Verbunden':'Nicht eingerichtet',d.oauth_client_configured?'ok':'bad');status('session-detail','session-bullet',d.authenticated?'Angemeldet':'Nicht angemeldet',d.authenticated?'ok':'warn')}catch(e){document.getElementById('top-status').textContent='Nicht erreichbar';status('oauth-detail','oauth-bullet','Nicht erreichbar','bad')}}
async function loadGuilds(){try{const data=await api('/api/guilds');guilds=data.guilds||[];document.getElementById('stat-guild-count').textContent=guilds.length;renderGuildChoices();document.getElementById('page-subtitle').textContent=`Du verwaltest ${guilds.length} Server`;document.getElementById('guild-message').textContent=guilds.length?'Wähle einen Server aus, um die Module zu öffnen.':'Keine Server gefunden.'}catch(e){document.getElementById('guild-message').textContent='Server konnten nicht geladen werden: '+e.message}}

async function loadSettings(guildId){
  try {
    const [channelsData, settingsData] = await Promise.all([
      api(`/api/guilds/${encodeURIComponent(guildId)}/channels`),
      api(`/api/guilds/${encodeURIComponent(guildId)}/settings`)
    ]);
    const channels = channelsData.channels || [];
    const settings = settingsData.settings || {};

    for(const key of DEFAULT_CHANNEL_FIELDS){
      const el = document.getElementById(key);
      if(!el) continue;
      el.innerHTML = '<option value="">Nicht festgelegt</option>';
      for(const c of channels){
        const o = document.createElement('option');
        o.value = c.id;
        o.textContent = '# ' + c.name;
        el.append(o);
      }
      if(settings[key] && !channels.some(c => c.id === String(settings[key]))){
        const o = document.createElement('option');
        o.value = settings[key];
        o.textContent = 'Gespeicherter Kanal (nicht verfügbar)';
        el.append(o);
      }
      el.value = settings[key] || '';
    }

    document.querySelectorAll('#guild-settings [name]').forEach(el=>{
      if(!DEFAULT_CHANNEL_FIELDS.includes(el.name)) el.value = settings[el.name] ?? '';
    });
    status('guild-detail','guild-bullet','Bereit','ok');
  } catch(e) {
    status('guild-detail','guild-bullet','Laden fehlgeschlagen','bad');
    toast('Einstellungen konnten nicht geladen werden: '+e.message);
  }
}

document.getElementById('server-toggle').addEventListener('click',openServerMenu);document.getElementById('back-servers').addEventListener('click',showServers);document.getElementById('back-modules').addEventListener('click',backToModuleNav);document.querySelectorAll('.nav-btn').forEach(b=>b.addEventListener('click',()=>{if(b.dataset.page==='servers')showServers();else if(b.dataset.page==='dashboard'){if(selectedGuild)setView('modules');else showServers()}}));
document.addEventListener('click',e=>{if(!document.getElementById('server-control').contains(e.target))closeServerMenu()});
document.getElementById('guild-settings').addEventListener('submit',async e=>{e.preventDefault();if(!selectedGuild)return;const payload=Object.fromEntries(new FormData(e.currentTarget).entries());for(const k of ['links_enabled','spam_enabled','raid_enabled','captcha_enabled','voice_xp_enabled','backup_enabled','team_role_changes_enabled','tickets_enabled'])payload[k]=Number(payload[k]||0);for(const k of ['spam_limit','spam_window_seconds','raid_join_count','raid_window_seconds','voice_xp_per_minute','backup_interval_hours'])payload[k]=Number(payload[k]||0);const button=e.currentTarget.querySelector('button[type="submit"]');button.disabled=true;button.textContent='Wird gespeichert…';try{await api(`/api/guilds/${encodeURIComponent(selectedGuild.id)}/settings`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});document.getElementById('save-message').textContent='Erfolgreich gespeichert.';toast('Einstellungen gespeichert.')}catch(err){document.getElementById('save-message').textContent='Speichern fehlgeschlagen: '+err.message;toast('Speichern fehlgeschlagen.')}finally{button.disabled=false;button.textContent='Einstellungen speichern'}});
loadAuth();
{% if logged_in %}loadGuilds();{% endif %}
const params=new URLSearchParams(location.search);if(params.get('login_error'))toast('Discord-Anmeldung fehlgeschlagen. OAuth-Einstellungen prüfen.');if(params.get('login_success')){toast('Erfolgreich angemeldet.');history.replaceState({},'',location.pathname)}
</script></body></html>"""

if __name__ == "__main__":
    from waitress import serve
    serve(app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))))
