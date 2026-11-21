import io
import json
import os
import secrets
import sqlite3
import time
import traceback
from functools import wraps
from urllib.parse import urlencode
import urllib.request

import requests
from dotenv import load_dotenv
from flask import Flask, Response, abort, jsonify, redirect, render_template_string, request, session, url_for

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ALLOWED_ROOT_IMAGES = {
    "logo.jpg": "IMG_8680.jpeg",
}

DATABASE_PATH = os.getenv("DATABASE_PATH", "warnings.db")
CLIENT_ID = os.getenv("DISCORD_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("DISCORD_CLIENT_SECRET", "")
BOT_TOKEN = os.getenv("DISCORD_TOKEN", "")
REDIRECT_URI = os.getenv("DISCORD_REDIRECT_URI", "http://localhost:5000/callback")
DISCORD_API = "https://discord.com/api/v10"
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
    "module_embeds": "{}",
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
MODULE_PRIMARY_CHANNEL = {
    "welcome": "welcome_channel_id",
    "support": "feedback_channel_id",
    "tickets": None,
    "moderation": "mod_log_channel_id",
    "verification": "captcha_channel_id",
    "private": "team_history_channel_id",
    "stats": "stats_channel_id",
    "rewards": None,
    "news": "application_channel_id",
    "backup": "backup_channel_id",
}
FIELD_GROUPS = [
    {"id": "welcome", "title": "Willkommen", "category": "ALLGEMEIN", "description": "Begrüßungen und Abschiedsnachrichten für neue Mitglieder verwalten.", "icon": "welcome", "fields": [
        ("welcome_channel_id", "Willkommenskanal", "channel"), ("leave_channel_id", "Abschiedskanal", "channel"),
        ("welcome_message", "Willkommensnachricht", "textarea"), ("leave_message", "Abschiedsnachricht", "textarea")]},
    {"id": "support", "title": "Support", "category": "ALLGEMEIN", "description": "Support-Kanäle, Rollen-Pings und Hilfeeinstellungen festlegen.", "icon": "support", "fields": [
        ("support_ping_role_id", "Support-Rolle", "role"), ("support_hours", "Supportzeiten", "textarea"),
        ("feedback_channel_id", "Feedback-Kanal", "channel"), ("suggestion_channel_id", "Vorschlagskanal", "channel")]},
    {"id": "tickets", "title": "Tickets", "category": "ALLGEMEIN", "description": "Ticket-System, Kategorie und Teamzugriff konfigurieren.", "icon": "tickets", "fields": [
        ("tickets_enabled", "Tickets aktiviert", "toggle"), ("ticket_category_id", "Ticket-Kategorie-ID", "text"),
        ("ticket_support_role_id", "Ticket-Support-Rolle", "role")]},
    {"id": "moderation", "title": "Moderation", "category": "MODERATION", "description": "Automatische Filter, Spam-Schutz und Raid-Erkennung steuern.", "icon": "moderation", "fields": [
        ("mod_log_channel_id", "Moderationslog-Kanal", "channel"), ("links_enabled", "Link-Filter", "toggle"),
        ("spam_enabled", "Spam-Filter", "toggle"), ("spam_limit", "Spam-Limit", "number"),
        ("spam_window_seconds", "Spam-Zeitfenster (Sek.)", "number"), ("raid_enabled", "Raid-Erkennung", "toggle"),
        ("raid_join_count", "Raid-Beitritte", "number"), ("raid_window_seconds", "Raid-Zeitfenster (Sek.)", "number"),
        ("honeypot_channel_id", "Honeypot-Kanal", "channel")]},
    {"id": "verification", "title": "Verifizierung", "category": "MODERATION", "description": "Captcha, Rolle und Nachricht für neue Mitglieder.", "icon": "verification", "fields": [
        ("captcha_enabled", "Captcha aktiviert", "toggle"), ("captcha_channel_id", "Captcha-Kanal", "channel"),
        ("verification_role_id", "Verifizierungsrolle", "role"), ("verification_message", "Verifizierungsnachricht", "textarea")]},
    {"id": "private", "title": "Private Kanäle", "category": "VERWALTUNG", "description": "Auto-Rollen und Team-Protokolle verwalten.", "icon": "private", "fields": [
        ("autorole_id", "Auto-Rolle", "role"), ("team_roles", "Teamrollen (JSON)", "textarea"),
        ("team_role_changes_enabled", "Rollenänderungen protokollieren", "toggle"), ("team_history_channel_id", "Team-Änderungslog", "channel")]},
    {"id": "stats", "title": "Server Statistiken", "category": "VERWALTUNG", "description": "Statistik- und AFK-Kanäle für deinen Server auswählen.", "icon": "stats", "fields": [
        ("stats_channel_id", "Statistik-Kanal", "channel"), ("afk_channel_id", "AFK-Kanal", "channel")]},
    {"id": "rewards", "title": "Belohnungen", "category": "VERWALTUNG", "description": "Voice-XP und Reaktionsrollen einrichten.", "icon": "rewards", "fields": [
        ("voice_xp_enabled", "Voice-XP aktiviert", "toggle"), ("voice_xp_per_minute", "XP pro Minute", "number"),
        ("voice_role_id", "Voice-Rolle", "role"), ("reaction_roles", "Reaktionsrollen (JSON)", "textarea")]},
    {"id": "news", "title": "Neuigkeiten", "category": "COMMUNITY", "description": "Bewerbungs- und Giveaway-Kanäle festlegen.", "icon": "news", "fields": [
        ("application_channel_id", "Bewerbungskanal", "channel"), ("giveaway_channel_id", "Giveaway-Kanal", "channel")]},
    {"id": "backup", "title": "Backups", "category": "SYSTEM", "description": "Backup-Kanal und automatisches Sicherungsintervall.", "icon": "backup", "fields": [
        ("backup_enabled", "Backups aktiviert", "toggle"), ("backup_channel_id", "Backup-Kanal", "channel"),
        ("backup_interval_hours", "Intervall (Stunden)", "number")]},
]
MODULE_ICON_MAP = {g["id"]: g["icon"] for g in FIELD_GROUPS}

app = Flask(__name__)
app.secret_key = SECRET_KEY or secrets.token_hex(32)
app.config.update(
    SESSION_PERMANENT=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=REDIRECT_URI.startswith("https://"),
    PERMANENT_SESSION_LIFETIME=60 * 60 * 12,
)


def no_cache_json(payload, status=200):
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    return resp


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
        conn.execute("CREATE TABLE IF NOT EXISTS user_guilds (discord_id TEXT PRIMARY KEY, guilds_json TEXT NOT NULL DEFAULT '[]')")
        conn.execute("""CREATE TABLE IF NOT EXISTS member_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            event_type TEXT NOT NULL CHECK(event_type IN ('join', 'leave')),
            created_at INTEGER NOT NULL
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_member_events_guild_time ON member_events(guild_id, event_type, created_at)")


ensure_db()


def save_user_guilds(discord_id, guilds):
    with get_db_connection() as conn:
        conn.execute(
            "INSERT INTO user_guilds(discord_id, guilds_json) VALUES(?, ?) ON CONFLICT(discord_id) DO UPDATE SET guilds_json=excluded.guilds_json",
            (str(discord_id), json.dumps(guilds, ensure_ascii=False)),
        )
        conn.commit()


def load_user_guilds(discord_id):
    if not discord_id:
        return []
    with get_db_connection() as conn:
        row = conn.execute("SELECT guilds_json FROM user_guilds WHERE discord_id=?", (str(discord_id),)).fetchone()
        if row:
            try:
                return json.loads(row["guilds_json"])
            except (TypeError, ValueError):
                return []
    return []


def sync_guild_meta_in_user_guilds(discord_id, guild_id, guild_info):
    if not discord_id or not isinstance(guild_info, dict):
        return
    name = guild_info.get("name")
    icon = guild_info.get("icon")
    if not name and icon is None:
        return
    guilds = load_user_guilds(discord_id)
    changed = False
    for g in guilds:
        if str(g.get("id")) == str(guild_id):
            if name and g.get("name") != name:
                g["name"] = name
                changed = True
            if "icon" in guild_info and g.get("icon") != icon:
                g["icon"] = icon
                changed = True
            break
    if changed:
        save_user_guilds(discord_id, guilds)


def require_login(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("discord_id"):
            if request.path.startswith("/api/"):
                return no_cache_json({"error": "not_authenticated", "login_url": url_for("login")}, 401)
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def manageable_guild(guild_id):
    if not guild_id.isdecimal():
        abort(400, "Ungültige Server-ID.")
    for guild in load_user_guilds(session.get("discord_id")):
        if guild.get("id") == guild_id and int(guild.get("permissions", "0")) & (0x8 | 0x20):
            return
    abort(403, "Du brauchst Administrator- oder Server verwalten-Berechtigung.")


def get_bot_token():
    return BOT_TOKEN or os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN") or ""


def discord_bot_request(method, endpoint, payload=None):
    token = get_bot_token()
    if not token:
        return None, "Kein DISCORD_TOKEN konfiguriert."
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bot {token}",
        "User-Agent": "DiscordBot (https://discord.com, 10)",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{DISCORD_API}{endpoint}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=8) as response:
            body = response.read().decode("utf-8", errors="replace")
            return (json.loads(body) if body else {}), None
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        return None, f"Discord HTTP {e.code}: {err_body[:180]}"
    except Exception as e:
        return None, str(e)


def discord_bot_get(endpoint):
    data, err = discord_bot_request("GET", endpoint)
    if err:
        print(f"Discord API Fehler ({endpoint}): {err}")
        return None
    return data


def fetch_text_channels(guild_id):
    data = discord_bot_get(f"/guilds/{guild_id}/channels")
    if not isinstance(data, list):
        return []
    categories = {str(c["id"]): c["name"] for c in data if c.get("type") == 4}
    channels = []
    for c in data:
        if c.get("type") == 0:
            parent_id = str(c.get("parent_id") or "")
            channels.append({
                "id": str(c["id"]),
                "name": c["name"],
                "category": categories.get(parent_id, ""),
                "position": c.get("position", 0),
            })
    channels.sort(key=lambda x: (x["category"], x["position"], x["name"]))
    return channels


def fetch_guild_roles(guild_id):
    data = discord_bot_get(f"/guilds/{guild_id}/roles")
    if not isinstance(data, list):
        return []
    roles = []
    for r in data:
        if str(r.get("id")) == str(guild_id):
            continue
        if r.get("managed"):
            continue
        color_int = int(r.get("color") or 0)
        color_hex = f"#{color_int:06x}" if color_int > 0 else "#22d3ee"
        roles.append({
            "id": str(r["id"]),
            "name": r.get("name", "Rolle"),
            "color": color_hex,
            "position": int(r.get("position") or 0),
        })
    roles.sort(key=lambda x: (-x["position"], x["name"].lower()))
    return roles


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
        max_len = 25000 if key == "module_embeds" else 2000
        result[key] = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value or "")[:max_len]
    return result


def replace_discord_vars(text, guild_name, username, member_count):
    return (
        (text or "")
        .replace("{user}", f"@{username}")
        .replace("{server}", guild_name)
        .replace("{memberCount}", str(member_count))
    )


def build_icon_png(icon_name):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    img = Image.new("RGBA", (64, 64), (10, 28, 36, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, 60, 60], radius=16, fill=(14, 148, 136, 255), outline=(103, 232, 249, 255), width=2)
    fg = (255, 255, 255, 255)
    if icon_name == "verification":
        draw.polygon([(32, 14), (48, 20), (48, 34), (32, 50), (16, 34), (16, 20)], fill=(34, 211, 238, 255), outline=fg)
        draw.line([(25, 32), (30, 37), (40, 27)], fill=fg, width=4)
    elif icon_name == "moderation":
        draw.line([(20, 44), (44, 20)], fill=fg, width=5)
        draw.line([(26, 18), (46, 38)], fill=(165, 243, 252, 255), width=4)
    elif icon_name == "tickets":
        draw.rounded_rectangle([14, 20, 50, 44], radius=6, outline=fg, width=3)
        draw.line([(32, 22), (32, 42)], fill=fg, width=2)
    elif icon_name == "support":
        draw.arc([16, 16, 48, 46], start=180, end=360, fill=fg, width=4)
        draw.rounded_rectangle([13, 30, 21, 44], radius=3, fill=fg)
        draw.rounded_rectangle([43, 30, 51, 44], radius=3, fill=fg)
    elif icon_name == "stats":
        draw.rectangle([18, 34, 24, 46], fill=fg)
        draw.rectangle([29, 24, 35, 46], fill=fg)
        draw.rectangle([40, 18, 46, 46], fill=fg)
    else:
        draw.ellipse([20, 20, 44, 44], outline=fg, width=4)
        draw.ellipse([28, 28, 36, 36], fill=(165, 243, 252, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@app.route("/api/embed-icon/<icon_name>.png")
def embed_icon_png(icon_name):
    clean = "".join(ch for ch in icon_name if ch.isalnum() or ch in ("_", "-"))[:32]
    png = build_icon_png(clean)
    if not png:
        abort(404)
    return Response(png, mimetype="image/png", headers={"Cache-Control": "public, max-age=86400"})


@app.route("/media/<asset_name>")
def serve_root_media(asset_name):
    filename = ALLOWED_ROOT_IMAGES.get(asset_name)
    if not filename:
        abort(404)
    filepath = os.path.join(BASE_DIR, filename)
    if not os.path.isfile(filepath):
        abort(404)
    with open(filepath, "rb") as f:
        data = f.read()
    return Response(data, mimetype="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


@app.errorhandler(Exception)
def handle_exception(e):
    return f"<pre style='background:#050b0e;color:#67e8f9;padding:20px;font-family:monospace'>{traceback.format_exc()}</pre>", 500


@app.route("/")
def index():
    safe_html = DASHBOARD_HTML.replace("{#", "{ #")
    return render_template_string(
        safe_html,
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
    return no_cache_json({
        "authenticated": bool(session.get("discord_id")),
        "username": session.get("username"),
        "oauth_client_configured": bool(CLIENT_ID and CLIENT_SECRET),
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
    code, state = request.args.get("code"), request.args.get("state", "")
    expected = session.pop("oauth_state", "")
    if not code or not expected or not secrets.compare_digest(state, expected):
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
    session["discord_id"] = str(user["id"])
    session["username"] = user.get("global_name") or user.get("username", "Discord User")
    session["avatar"] = user.get("avatar")
    cleaned_guilds = [
        {
            "id": str(g.get("id", "")),
            "name": g.get("name", "Unbenannter Server"),
            "icon": g.get("icon"),
            "permissions": str(g.get("permissions", "0")),
        }
        for g in guild_response.json()
    ]
    save_user_guilds(user["id"], cleaned_guilds)
    return redirect(url_for("index", login_success="1"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/api/guilds")
@require_login
def list_guilds():
    guilds = [g for g in load_user_guilds(session.get("discord_id")) if int(g.get("permissions", "0")) & (0x8 | 0x20)]
    ids = [g["id"] for g in guilds]
    configured = set()
    if ids:
        marks = ",".join("?" for _ in ids)
        with get_db_connection() as conn:
            configured = {
                r["guild_id"]
                for r in conn.execute(f"SELECT guild_id FROM guild_config WHERE guild_id IN ({marks})", ids).fetchall()
            }
    return no_cache_json({
        "guilds": [
            {
                "id": g["id"],
                "name": g.get("name", "Unbenannter Server"),
                "icon": g.get("icon"),
                "configured": g["id"] in configured,
            }
            for g in guilds
        ]
    })


@app.route("/api/guilds/<guild_id>/channels")
@app.route("/api/channels/<guild_id>")
@app.route("/api/channels")
@require_login
def api_guild_channels(guild_id=None):
    if not guild_id or guild_id == "undefined":
        guild_id = request.args.get("guild_id", "")
    manageable_guild(guild_id)
    channels = fetch_text_channels(guild_id)
    return no_cache_json({"channels": channels})


@app.route("/api/guilds/<guild_id>/roles")
@require_login
def api_guild_roles(guild_id):
    manageable_guild(guild_id)
    roles = fetch_guild_roles(guild_id)
    return no_cache_json({"roles": roles})


@app.route("/api/guilds/<guild_id>/member-event", methods=["POST"])
def record_member_event(guild_id):
    auth_header = request.headers.get("Authorization", "")
    bot_token = get_bot_token()
    if not bot_token or auth_header != f"Bot {bot_token}":
        abort(401, "Nicht autorisiert.")
    if not guild_id.isdecimal():
        abort(400, "Ungültige Server-ID.")
    payload = request.get_json(silent=True) or {}
    event_type = str(payload.get("event_type") or "").strip().lower()
    if event_type not in ("join", "leave"):
        abort(400, "event_type muss 'join' oder 'leave' sein.")
    with get_db_connection() as conn:
        conn.execute(
            "INSERT INTO member_events(guild_id, event_type, created_at) VALUES(?, ?, ?)",
            (guild_id, event_type, int(time.time())),
        )
        conn.commit()
    return no_cache_json({"ok": True})


@app.route("/api/guilds/<guild_id>/overview")
@require_login
def guild_overview(guild_id):
    manageable_guild(guild_id)
    guild_info = discord_bot_get(f"/guilds/{guild_id}?with_counts=true") or {}
    channels_raw = discord_bot_get(f"/guilds/{guild_id}/channels") or []

    if isinstance(guild_info, dict) and guild_info.get("id"):
        sync_guild_meta_in_user_guilds(session.get("discord_id"), guild_id, guild_info)

    member_count = guild_info.get("approximate_member_count") or guild_info.get("member_count") or "—"
    roles_list = guild_info.get("roles") if isinstance(guild_info.get("roles"), list) else None
    roles_count = (max(0, len(roles_list) - 1) if roles_list is not None else "—")
    text_channels = [c for c in channels_raw if isinstance(c, dict) and c.get("type") in (0, 2, 5)]
    categories = [c for c in channels_raw if isinstance(c, dict) and c.get("type") == 4]

    now_ts = int(time.time())
    week_ago = now_ts - (7 * 24 * 3600)
    with get_db_connection() as conn:
        joins_7d = conn.execute(
            "SELECT COUNT(*) AS cnt FROM member_events WHERE guild_id=? AND event_type='join' AND created_at>=?",
            (guild_id, week_ago),
        ).fetchone()["cnt"]
        leaves_7d = conn.execute(
            "SELECT COUNT(*) AS cnt FROM member_events WHERE guild_id=? AND event_type='leave' AND created_at>=?",
            (guild_id, week_ago),
        ).fetchone()["cnt"]

    numeric_members = member_count if isinstance(member_count, int) and member_count > 0 else None
    if numeric_members:
        join_pct = f"+{(joins_7d / numeric_members) * 100:.1f}%"
        leave_pct = f"-{(leaves_7d / numeric_members) * 100:.1f}%"
    else:
        join_pct = f"+{joins_7d} (7T)" if joins_7d else "0.0%"
        leave_pct = f"-{leaves_7d} (7T)" if leaves_7d else "0.0%"

    return no_cache_json({
        "name": guild_info.get("name"),
        "icon": guild_info.get("icon"),
        "members": member_count,
        "channels": len(text_channels) if channels_raw else "—",
        "categories": len(categories) if channels_raw else 0,
        "roles": roles_count,
        "bot_in_guild": bool(guild_info),
        "joins_7d": joins_7d,
        "leaves_7d": leaves_7d,
        "join_pct": join_pct,
        "leave_pct": leave_pct,
    })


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
        if selected and allowed and not selected.issubset(allowed):
            abort(400, "Bitte wähle nur Textkanäle dieses Servers aus.")

        config = parse_payload(payload)

        with get_db_connection() as conn:
            conn.execute(
                """INSERT INTO guild_config(guild_id, config_json)
                   VALUES(?, ?)
                   ON CONFLICT(guild_id) DO UPDATE SET config_json=excluded.config_json""",
                (guild_id, json.dumps(config, ensure_ascii=False)),
            )
            conn.commit()

    return no_cache_json({"settings": get_config(guild_id)})


@app.route("/api/guilds/<guild_id>/send-embed", methods=["POST"])
@require_login
def send_guild_embed(guild_id):
    manageable_guild(guild_id)
    payload = request.get_json(silent=True) or {}
    channel_id = str(payload.get("channel_id") or "").strip()
    if not channel_id or not channel_id.isdecimal():
        return jsonify({"error": "Bitte wähle zuerst einen gültigen Zielkanal in diesem Modul aus."}), 400

    guild_name = next((g.get("name") for g in load_user_guilds(session.get("discord_id")) if g.get("id") == guild_id), "Discord Server")
    guild_info = discord_bot_get(f"/guilds/{guild_id}?with_counts=true") or {}
    member_count = guild_info.get("approximate_member_count") or guild_info.get("member_count") or "—"
    username = session.get("username") or "Admin"

    module_id = str(payload.get("module_id") or "").strip()
    module_title = str(payload.get("module_title") or "").strip()
    icon_key = MODULE_ICON_MAP.get(module_id, "overview")

    enabled = bool(payload.get("enabled", 1))
    content = replace_discord_vars(str(payload.get("content") or ""), guild_name, username, member_count).strip()
    title = replace_discord_vars(str(payload.get("title") or ""), guild_name, username, member_count).strip()
    desc = replace_discord_vars(str(payload.get("description") or ""), guild_name, username, member_count).strip()
    footer = replace_discord_vars(str(payload.get("footer") or ""), guild_name, username, member_count).strip()
    image = str(payload.get("image") or "").strip()
    color_hex = str(payload.get("color") or "#22d3ee").lstrip("#")
    try:
        color_int = int(color_hex[:6], 16)
    except ValueError:
        color_int = 0x22D3EE

    base_url = request.url_root.rstrip("/")
    icon_url = f"{base_url}/api/embed-icon/{icon_key}.png" if base_url.startswith("https://") else ""

    msg_body = {}
    if content:
        msg_body["content"] = content[:2000]

    if enabled:
        embed_obj = {"color": color_int}
        effective_title = title or module_title
        if effective_title:
            embed_obj["title"] = effective_title[:256]
        if icon_url:
            embed_obj["author"] = {"name": "Solis", "icon_url": icon_url}
        if desc:
            embed_obj["description"] = desc[:4000]
        if footer:
            embed_obj["footer"] = {"text": footer[:2048]}
        if image.startswith(("http://", "https://")):
            embed_obj["image"] = {"url": image[:1000]}
        msg_body["embeds"] = [embed_obj]

    if not msg_body.get("content") and not msg_body.get("embeds"):
        return jsonify({"error": "Nachricht oder Embed ist leer – bitte Text eingeben."}), 400

    res, err = discord_bot_request("POST", f"/channels/{channel_id}/messages", msg_body)
    if err and "author" in msg_body.get("embeds", [{}])[0]:
        del msg_body["embeds"][0]["author"]
        res, err = discord_bot_request("POST", f"/channels/{channel_id}/messages", msg_body)
    if err:
        return jsonify({"error": f"Konnte Embed nicht senden: {err}"}), 502

    return jsonify({"ok": True, "message_id": (res or {}).get("id")})


DASHBOARD_HTML = """<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#04090d"><title>Solis | Dashboard</title>
<style>
:root{
  color-scheme:dark;
  --bg:#04090d;
  --sidebar:rgba(7,16,22,.82);
  --panel:rgba(10,22,29,.78);
  --panel-hover:rgba(15,32,42,.88);
  --input:rgba(6,13,18,.82);
  --line:rgba(34,211,238,.18);
  --line-strong:rgba(34,211,238,.42);
  --text:#effbfd;
  --muted:#8bb2be;
  --accent:#22d3ee;
  --accent2:#0d9488;
  --accent-bright:#67e8f9;
  --accent-soft:rgba(34,211,238,.16);
  --green:#34d399;
  --yellow:#fbbf24;
  --red:#fb7185;
  --radius:16px;
}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;background:var(--bg);color:var(--text);font:14px Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;overflow-x:hidden;position:relative}
button,input,select,textarea{font:inherit}
a{color:inherit;text-decoration:none}
[hidden]{display:none!important}

.space-bg{
  position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden;
  background:
    radial-gradient(circle at 72% 14%,rgba(20,184,166,.22),transparent 42%),
    radial-gradient(circle at 18% 72%,rgba(34,211,238,.14),transparent 48%),
    linear-gradient(180deg,#050d12 0%,#03070a 100%);
}
.space-vignette{
  position:fixed;inset:0;z-index:0;pointer-events:none;
  background:linear-gradient(180deg,rgba(4,9,13,.45) 0%,rgba(4,9,13,.84) 100%);
}

.layout{position:relative;z-index:1;display:grid;grid-template-columns:265px minmax(0,1fr);min-height:100vh}

.role-svg-badge{
  width:28px;height:28px;border-radius:8px;
  display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;
  background:linear-gradient(145deg,rgba(34,211,238,.22),rgba(13,148,136,.14));
  border:1px solid rgba(34,211,238,.36);
  color:#a5f3fc;
  box-shadow:0 3px 12px rgba(13,148,136,.22),inset 0 1px 0 rgba(255,255,255,.16);
  transition:.15s;
}
.role-svg-badge svg{width:15px;height:15px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.role-svg-badge.lg{width:34px;height:34px;border-radius:10px}
.role-svg-badge.lg svg{width:18px;height:18px}
.nav-btn:hover .role-svg-badge,.nav-btn.active .role-svg-badge{
  background:linear-gradient(145deg,rgba(34,211,238,.34),rgba(13,148,136,.25));
  border-color:rgba(103,232,249,.65);
  color:#ffffff;
  box-shadow:0 0 14px rgba(34,211,238,.35);
}

.sidebar{
  position:sticky;top:0;height:100vh;padding:18px 14px;
  border-right:1px solid var(--line);
  background:var(--sidebar);
  backdrop-filter:blur(20px) saturate(145%);
  -webkit-backdrop-filter:blur(20px) saturate(145%);
  display:flex;flex-direction:column;overflow-y:auto
}
.sidebar::-webkit-scrollbar{width:5px}
.sidebar::-webkit-scrollbar-thumb{background:rgba(34,211,238,.2);border-radius:10px}
.brand{display:flex;align-items:center;gap:12px;padding:6px 10px 18px;font-size:20px;font-weight:850;letter-spacing:-.4px}
.brand-mark{position:relative;width:34px;height:34px;display:grid;place-items:center;border-radius:11px;background:linear-gradient(135deg,#22d3ee,#0d9488);font-weight:900;box-shadow:0 6px 20px rgba(20,184,166,.35);overflow:hidden}
.brand-mark img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}

.server-control{position:relative;margin:0 4px 12px}
.server-toggle{width:100%;display:flex;align-items:center;gap:10px;padding:9px 11px;border:1px solid var(--line);border-radius:11px;background:rgba(255,255,255,.03);color:var(--text);cursor:pointer;text-align:left;transition:.15s}
.server-toggle:hover{background:rgba(34,211,238,.08);border-color:var(--line-strong)}
.server-symbol{width:28px;height:28px;display:grid;place-items:center;border-radius:8px;background:var(--accent-soft);color:var(--accent-bright);font-weight:800;font-size:12px;overflow:hidden}
.server-symbol img{width:100%;height:100%;object-fit:cover}
.server-meta{min-width:0;flex:1}
.server-meta small{display:block;color:var(--muted);font-size:9px;text-transform:uppercase;letter-spacing:.6px}
.server-meta strong{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12px;margin-top:1px}
.chevron{color:var(--muted);transition:transform .15s}
.server-control.open .chevron{transform:rotate(180deg)}
.server-menu{position:absolute;z-index:20;top:calc(100% + 6px);left:0;right:0;max-height:280px;overflow:auto;padding:5px;border:1px solid var(--line-strong);border-radius:12px;background:rgba(9,21,28,.96);backdrop-filter:blur(18px);box-shadow:0 18px 38px rgba(0,0,0,.65)}
.server-option{width:100%;display:flex;align-items:center;gap:9px;padding:8px;border:0;border-radius:8px;background:transparent;color:var(--text);text-align:left;cursor:pointer;font-size:12px}
.server-option:hover{background:var(--accent-soft)}
.server-option img,.server-option .guild-fallback{width:26px;height:26px;border-radius:50%;object-fit:cover}
.guild-fallback{display:grid;place-items:center;background:#10252e;color:var(--accent-bright);font-size:10px;font-weight:800}

.sidebar-search{margin:0 4px 14px}
.sidebar-search input{width:100%;padding:8px 11px;border:1px solid var(--line);border-radius:9px;background:rgba(255,255,255,.03);color:var(--text);font-size:12px;outline:none}
.sidebar-search input:focus{border-color:var(--accent)}

.nav-section-title{margin:14px 10px 6px;color:#6c93a1;text-transform:uppercase;letter-spacing:1.1px;font-size:10px;font-weight:800}
.nav{display:grid;gap:4px}
.nav-btn{width:100%;display:flex;align-items:center;gap:11px;padding:7px 10px;border:0;border-radius:10px;background:transparent;color:#a5c7d3;cursor:pointer;text-align:left;font-size:13px;font-weight:600;transition:.14s}
.nav-btn:hover{background:rgba(34,211,238,.07);color:#fff}
.nav-btn.active{background:linear-gradient(90deg,rgba(34,211,238,.24),rgba(13,148,136,.08));color:#fff;box-shadow:inset 2px 0 0 var(--accent)}
.nav-badge{margin-left:auto;width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 8px var(--green)}

.sidebar-spacer{flex:1;min-height:16px}
.sidebar-footer{border-top:1px solid var(--line);padding-top:12px;margin-top:8px;display:grid;gap:8px}
.profile{display:flex;align-items:center;gap:10px;padding:6px 8px;border-radius:10px}
.profile-avatar{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(145deg,#22d3ee,#0f766e);font-weight:800;font-size:13px}
.profile-info{min-width:0;flex:1}
.profile-name{font-size:12.5px;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.profile-sub{font-size:10px;color:var(--muted)}

.main{min-width:0;padding:0 34px 48px}
.topbar{height:66px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line);gap:14px}
.breadcrumb{font-size:12px;color:var(--muted);display:flex;align-items:center;gap:8px}
.breadcrumb strong{color:#effbfd;font-weight:600}
.top-right{display:flex;align-items:center;gap:12px}
.live{
  display:flex;align-items:center;gap:8px;padding:6px 12px;
  border:1px solid var(--line);border-radius:999px;
  background:rgba(10,22,29,.78);
  color:#d5f4f8;font-size:11px
}
.live-dot{width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 10px var(--green)}

.content{max-width:1180px;margin:0 auto}

.hero-banner{
  position:relative;margin:22px 0 18px;padding:24px 26px;
  border-radius:18px;border:1px solid var(--line-strong);
  background:
    radial-gradient(circle at 78% 25%,rgba(34,211,238,.28),transparent 46%),
    linear-gradient(135deg,rgba(11,28,36,.92) 0%,rgba(7,16,22,.94) 100%);
  box-shadow:0 16px 40px rgba(0,0,0,.45),0 0 28px rgba(34,211,238,.12);
  display:flex;align-items:flex-start;justify-content:space-between;gap:18px;overflow:hidden;
}
.hero-title-wrap{border-left:3px solid var(--accent);padding-left:16px}
.hero-title{margin:0;font-size:28px;font-weight:850;letter-spacing:-.6px;color:#fff}
.hero-sub{margin:5px 0 0;color:var(--muted);font-size:13.5px}
.hero-right{display:flex;align-items:center;gap:10px;flex-wrap:wrap;z-index:1}
.server-pill-badge{
  display:inline-flex;align-items:center;gap:8px;padding:7px 14px;
  border-radius:999px;border:1px solid rgba(52,211,153,.4);
  background:rgba(16,185,129,.12);color:#a7f3d0;font-size:12px;font-weight:700;
}
.server-pill-badge .dot{width:8px;height:8px;border-radius:50%;background:var(--green);box-shadow:0 0 8px var(--green)}
.hero-icon-btn{
  width:34px;height:34px;border-radius:9px;border:1px solid var(--line);
  background:rgba(255,255,255,.04);color:var(--accent-bright);
  display:inline-flex;align-items:center;justify-content:center;cursor:pointer;transition:.15s;
}
.hero-icon-btn:hover{border-color:var(--accent);background:var(--accent-soft)}
.hero-icon-btn svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:2}

.kpi-strip{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-bottom:18px}
.stat-box{
  padding:16px 18px;border-radius:16px;
  border:1px solid var(--line);
  background:linear-gradient(155deg,rgba(12,27,35,.84),rgba(7,16,22,.82));
  box-shadow:0 12px 28px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,255,255,.08);
  transition:.15s;
}
.stat-box:hover{border-color:var(--line-strong)}
.stat-box.accent-card{
  border-color:rgba(34,211,238,.45);
  background:linear-gradient(155deg,rgba(14,42,52,.88),rgba(8,21,28,.86));
}
.stat-top{display:flex;align-items:center;gap:14px}
.stat-icon{
  width:42px;height:42px;border-radius:12px;
  display:grid;place-items:center;flex-shrink:0;
  background:rgba(34,211,238,.12);border:1px solid rgba(34,211,238,.28);color:var(--accent-bright);
}
.stat-icon svg{width:20px;height:20px;stroke:currentColor;fill:none;stroke-width:2}
.stat-num{font-size:24px;font-weight:850;line-height:1.1;letter-spacing:-.5px;color:#fff}
.stat-sub-row{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:5px}
.stat-label{font-size:12.5px;color:var(--muted);font-weight:500}
.pct-up{font-size:11.5px;font-weight:750;color:var(--green)}
.pct-down{font-size:11.5px;font-weight:750;color:var(--red)}
.pct-neutral{font-size:11.5px;font-weight:700;color:var(--muted)}

.mid-grid{display:grid;grid-template-columns:1.35fr 1fr;gap:16px;margin-bottom:18px}
.panel{
  padding:20px 22px;border:1px solid var(--line);border-radius:var(--radius);
  background:linear-gradient(155deg,rgba(12,27,35,.82),rgba(7,16,22,.78));
  box-shadow:0 14px 36px rgba(0,0,0,.38),inset 0 1px 0 rgba(255,255,255,.08);
  margin-bottom:18px;
}
.mid-grid .panel{margin-bottom:0}
.panel-head{display:flex;align-items:center;justify-content:space-between;gap:14px;margin-bottom:16px;flex-wrap:wrap}
.panel-title-wrap{display:flex;align-items:center;gap:11px}
.panel-title{margin:0;font-size:16px;font-weight:750;display:flex;align-items:center;gap:9px}
.panel-desc{margin:4px 0 0;color:var(--muted);font-size:12px;line-height:1.5}

.range-select{
  padding:6px 12px;border-radius:9px;border:1px solid var(--line);
  background:rgba(7,17,23,.85);color:var(--text);font-size:12px;cursor:pointer;outline:none;
}
.range-select:focus{border-color:var(--accent)}

.chart-wrap{position:relative;height:215px;width:100%}
.chart-wrap canvas{width:100%!important;height:100%!important;display:block}

.cmd-list{display:grid;gap:13px}
.cmd-row{display:grid;grid-template-columns:72px 1fr 54px;align-items:center;gap:12px}
.cmd-name{font-weight:700;font-size:13px;color:#e6f9fc;font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.cmd-track{height:7px;border-radius:999px;background:rgba(255,255,255,.08);overflow:hidden}
.cmd-fill{height:100%;border-radius:999px;background:linear-gradient(90deg,var(--accent2),var(--accent));transition:width .35s ease}
.cmd-val{text-align:right;font-weight:750;font-size:12.5px;color:#dff7fb}

.bottom-grid{display:grid;grid-template-columns:1.35fr 1fr;gap:16px;margin-bottom:18px}
.news-link{font-size:12px;font-weight:700;color:var(--accent-bright);display:inline-flex;align-items:center;gap:4px}
.news-link:hover{text-decoration:underline}
.news-item{
  display:flex;align-items:flex-start;justify-content:space-between;gap:14px;
  padding:12px 14px;border-radius:12px;border:1px solid rgba(34,211,238,.12);
  background:rgba(6,15,20,.65);
}
.news-dot{width:9px;height:9px;border-radius:50%;background:var(--accent);box-shadow:0 0 8px var(--accent);margin-top:5px;flex-shrink:0}
.news-title{font-weight:750;font-size:13.5px;color:#fff}
.news-desc{font-size:12px;color:var(--muted);margin-top:3px;line-height:1.45}
.news-date{font-size:11.5px;color:var(--muted);white-space:nowrap}

.quick-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.quick-btn{
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;
  padding:14px 8px;border-radius:12px;border:1px solid var(--line);
  background:rgba(7,17,23,.75);color:#dff7fb;cursor:pointer;font-size:12px;font-weight:650;transition:.14s;
}
.quick-btn:hover{border-color:var(--accent);background:var(--accent-soft);transform:translateY(-2px)}
.quick-btn svg{width:19px;height:19px;stroke:var(--accent-bright);fill:none;stroke-width:2}

.progress-track{height:8px;border-radius:999px;background:rgba(255,255,255,.08);overflow:hidden;margin:14px 0 18px}
.progress-fill{height:100%;background:linear-gradient(90deg,var(--accent2),var(--accent));border-radius:999px;transition:width .35s ease}

.cat-status-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.cat-pill{
  padding:11px 14px;border:1px solid var(--line);border-radius:11px;
  background:rgba(8,19,25,.72);
  display:flex;align-items:center;justify-content:space-between;font-size:12px
}
.cat-pill strong{color:var(--accent-bright);font-weight:750}

.status-pills{display:flex;flex-wrap:wrap;gap:9px}
.pill-tag{
  display:inline-flex;align-items:center;gap:7px;padding:7px 12px;
  border:1px solid var(--line);border-radius:999px;
  background:rgba(8,19,25,.72);
  font-size:11px;font-weight:700;letter-spacing:.4px;color:#cde8f0
}
.pill-dot{width:7px;height:7px;border-radius:50%;background:var(--green)}
.pill-dot.warn{background:var(--yellow)}
.pill-dot.bad{background:var(--red)}

.guild-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:15px}
.guild-card{
  position:relative;min-height:185px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;padding:18px;
  border:1px solid var(--line);border-radius:15px;
  background:linear-gradient(155deg,rgba(13,30,39,.82),rgba(7,16,22,.78));
  cursor:pointer;transition:.16s
}
.guild-card:hover{transform:translateY(-3px);border-color:var(--accent);background:linear-gradient(155deg,rgba(17,41,53,.9),rgba(9,22,30,.85))}
.guild-card img,.guild-avatar{width:64px;height:64px;border-radius:50%;object-fit:cover}
.guild-avatar{display:grid;place-items:center;background:#0e242e;border:1px solid rgba(34,211,238,.25);color:var(--accent-bright);font-size:20px;font-weight:800}
.guild-name{max-width:100%;padding:7px 14px;border-radius:9px;background:rgba(255,255,255,.06);color:#f2fbfd;text-align:center;overflow-wrap:anywhere;font-weight:650;font-size:13px}
.guild-status{position:absolute;top:12px;right:12px;padding:4px 8px;border-radius:999px;background:rgba(52,211,153,.16);color:#6ee7b7;font-size:10px;font-weight:700}
.guild-placeholder{min-height:180px;display:grid;place-items:center;border:1px dashed rgba(34,211,238,.28);border-radius:15px;color:var(--muted);font-size:13px}

.button{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:38px;padding:0 16px;border:1px solid transparent;border-radius:10px;background:linear-gradient(135deg,var(--accent),var(--accent2));color:#041014;font-size:12.5px;font-weight:800;cursor:pointer;transition:.15s}
.button:hover{filter:brightness(1.08);transform:translateY(-1px)}
.button:disabled{opacity:.55;cursor:not-allowed;transform:none}
.button.secondary{border-color:var(--line);background:rgba(255,255,255,.04);color:#d9f5fa;font-weight:700}
.button.send-btn{border-color:rgba(52,211,153,.45);background:linear-gradient(135deg,#10b981,#047857);color:#fff}

.fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:15px}
.field.full{grid-column:1/-1}
.field label{display:block;margin:0 0 7px;color:#bce2ec;font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:.5px}
.field input,.field select,.field textarea{
  width:100%;min-height:44px;border:1px solid var(--line);border-radius:11px;
  background:var(--input);color:#effbfd;padding:10px 13px;outline:none;font-size:13px;transition:.15s
}
.field textarea{min-height:82px;resize:vertical}
.field input:focus,.field select:focus,.field textarea:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(34,211,238,.16)}

.ch-picker,.role-picker{position:relative}
.ch-trigger,.role-trigger{
  width:100%;min-height:44px;display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 13px;
  border:1px solid var(--line);border-radius:11px;
  background:linear-gradient(180deg,rgba(10,24,32,.86),rgba(7,16,22,.82));
  color:#effbfd;cursor:pointer;text-align:left;transition:.15s
}
.ch-trigger:hover,.role-trigger:hover{border-color:var(--line-strong)}
.ch-trigger.open,.role-trigger.open{border-color:var(--accent);box-shadow:0 0 0 3px rgba(34,211,238,.16)}
.ch-trigger-left,.role-trigger-left{display:flex;align-items:center;gap:9px;min-width:0;flex:1}
.ch-hash{width:24px;height:24px;border-radius:7px;background:rgba(34,211,238,.15);color:var(--accent-bright);display:grid;place-items:center;font-weight:800;font-size:13px;flex-shrink:0}
.role-dot{width:12px;height:12px;border-radius:50%;background:var(--accent);flex-shrink:0}
.ch-trigger.empty .ch-hash,.role-trigger.empty .role-dot{background:rgba(255,255,255,.12);color:var(--muted)}
.ch-name,.role-name{font-weight:600;font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ch-trigger.empty .ch-name,.role-trigger.empty .role-name{color:var(--muted);font-weight:500}
.ch-cat-badge{padding:2px 7px;border-radius:6px;background:rgba(255,255,255,.06);color:var(--muted);font-size:10px;font-weight:600;white-space:nowrap}
.ch-arrow,.role-arrow{color:var(--muted);font-size:12px;transition:transform .15s}
.ch-trigger.open .ch-arrow,.role-trigger.open .role-arrow{transform:rotate(180deg)}

.ch-dropdown,.role-dropdown{position:absolute;z-index:35;top:calc(100% + 6px);left:0;right:0;border:1px solid var(--line-strong);border-radius:13px;background:rgba(9,21,28,.96);backdrop-filter:blur(20px);box-shadow:0 20px 45px rgba(0,0,0,.72);overflow:hidden;animation:popIn .12s ease}
@keyframes popIn{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:translateY(0)}}
.ch-search-box,.role-search-box{padding:9px;border-bottom:1px solid var(--line);background:rgba(7,16,22,.85)}
.ch-search-box input,.role-search-box input{width:100%;min-height:34px;padding:6px 10px;border:1px solid var(--line);border-radius:8px;background:rgba(5,12,17,.9);color:var(--text);font-size:12px}
.ch-list,.role-list{max-height:230px;overflow-y:auto;padding:6px}
.ch-group-label{padding:7px 9px 4px;font-size:10px;font-weight:800;letter-spacing:.8px;text-transform:uppercase;color:#6c93a1}
.ch-option,.role-option{width:100%;display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 10px;border:0;border-radius:8px;background:transparent;color:#d6eef4;cursor:pointer;text-align:left;font-size:12.5px;transition:.1s}
.ch-option:hover,.role-option:hover{background:rgba(34,211,238,.15);color:#fff}
.ch-option.selected,.role-option.selected{background:rgba(34,211,238,.22);color:#fff;font-weight:700}
.ch-option-left,.role-option-left{display:flex;align-items:center;gap:8px;min-width:0}
.ch-option-hash{color:var(--muted);font-weight:800}
.ch-option.selected .ch-option-hash{color:var(--accent-bright)}
.ch-check{color:var(--green);font-weight:800;font-size:12px}
.ch-clear{color:var(--red)}

.embed-builder-wrap{margin-top:24px;padding-top:22px;border-top:1px solid var(--line)}
.embed-builder-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px;flex-wrap:wrap}
.embed-builder-title{display:flex;align-items:center;gap:9px;font-size:14.5px;font-weight:800;flex-wrap:wrap}
.embed-badge{padding:3px 8px;border-radius:6px;background:var(--accent-soft);color:var(--accent-bright);font-size:10px;font-weight:800;letter-spacing:.6px;text-transform:uppercase}
.embed-actions-top{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.embed-toggle-row{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted);cursor:pointer}
.embed-toggle-row input{accent-color:var(--accent);width:16px;height:16px;cursor:pointer}

.embed-grid{display:grid;grid-template-columns:1.05fr 0.95fr;gap:18px;align-items:start}
.embed-form-card{padding:16px;border:1px solid var(--line);border-radius:13px;background:rgba(8,19,25,.72);display:grid;gap:12px}
.embed-row-2{display:grid;grid-template-columns:1fr 110px;gap:10px}
.embed-field label{display:block;margin-bottom:5px;font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;color:#a8cfd9}
.embed-field input[type="text"],.embed-field textarea{width:100%;min-height:38px;padding:8px 11px;border:1px solid var(--line);border-radius:9px;background:rgba(6,13,18,.82);color:#effbfd;font-size:12.5px;outline:none}
.embed-field textarea{min-height:74px;resize:vertical}
.embed-field input:focus,.embed-field textarea:focus{border-color:var(--accent)}
.color-input-wrap{display:flex;align-items:center;gap:6px;height:38px;padding:4px 8px;border:1px solid var(--line);border-radius:9px;background:rgba(6,13,18,.82)}
.color-input-wrap input[type="color"]{width:26px;height:26px;border:0;background:transparent;padding:0;cursor:pointer}
.color-input-wrap span{font-size:11px;color:var(--muted);font-family:monospace}
.var-chips{display:flex;flex-wrap:wrap;gap:6px}
.var-chip{padding:4px 8px;border:1px solid var(--line);border-radius:6px;background:rgba(255,255,255,.04);color:#bfe6ef;font-size:11px;cursor:pointer}
.var-chip:hover{border-color:var(--accent);color:#fff}

.dc-preview-box{border:1px solid rgba(255,255,255,.12);border-radius:13px;background:rgba(31,34,40,.92);padding:16px;font-family:"gg sans","Noto Sans","Helvetica Neue",Helvetica,Arial,sans-serif;color:#dbdee1}
.dc-preview-label{font-size:10px;font-weight:800;letter-spacing:.8px;text-transform:uppercase;color:#949ba4;margin-bottom:12px;display:flex;align-items:center;justify-content:space-between}
.dc-msg{display:flex;gap:14px;align-items:flex-start}
.dc-avatar{position:relative;width:40px;height:40px;border-radius:50%;background:linear-gradient(135deg,#22d3ee,#0d9488);display:grid;place-items:center;color:#fff;font-weight:900;font-size:16px;flex-shrink:0;overflow:hidden}
.dc-avatar img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.dc-body{min-width:0;flex:1}
.dc-header{display:flex;align-items:center;gap:6px;margin-bottom:4px}
.dc-bot-name{font-weight:600;font-size:15px;color:#f2f3f5}
.dc-bot-tag{background:#0d9488;color:#fff;font-size:10px;font-weight:700;padding:1px 5px;border-radius:4px;line-height:1.3}
.dc-time{font-size:11.5px;color:#949ba4}
.dc-content{font-size:14px;line-height:1.38;color:#dbdee1;white-space:pre-wrap;word-break:break-word;margin-bottom:6px}
.dc-mention{background:rgba(34,211,238,.22);color:#a5f3fc;padding:0 3px;border-radius:3px;font-weight:500}
.dc-embed{display:flex;max-width:460px;background:#191c22;border-radius:12px;border:1px solid rgba(255,255,255,.14);padding:14px 16px;gap:12px}
.dc-embed-inner{min-width:0;flex:1}
.dc-embed-author{display:flex;align-items:center;gap:7px;font-size:15px;font-weight:700;color:#ffffff;margin-bottom:8px}
.dc-embed-author-icon{display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:6px;background:rgba(34,211,238,.18);color:var(--accent-bright)}
.dc-embed-author-icon svg{width:13px;height:13px;stroke:currentColor;fill:none;stroke-width:2.2}
.dc-embed-title{font-size:14.5px;font-weight:700;color:#f2f3f5;margin-bottom:6px;word-break:break-word}
.dc-embed-desc{font-size:13.5px;line-height:1.42;color:#dbdee1;white-space:pre-wrap;word-break:break-word}
.dc-embed-image{margin-top:12px;max-width:100%;max-height:180px;border-radius:8px;object-fit:cover;display:block}
.dc-embed-footer{margin-top:10px;font-size:11.5px;color:#949ba4}

.save-row{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:20px;padding-top:16px;border-top:1px solid var(--line)}
#save-message,#guild-message{min-height:16px;color:var(--muted);font-size:12px}

.toast{position:fixed;right:22px;bottom:22px;max-width:min(360px,calc(100vw - 32px));padding:12px 16px;border:1px solid var(--line-strong);border-radius:12px;background:rgba(10,24,32,.95);backdrop-filter:blur(16px);color:#effbfd;font-size:12px;font-weight:600;box-shadow:0 12px 30px rgba(0,0,0,.5);opacity:0;transform:translateY(8px);transition:.2s;z-index:50}
.toast.show{opacity:1;transform:translateY(0)}

@media(max-width:1120px){.kpi-strip{grid-template-columns:repeat(2,minmax(0,1fr))}.mid-grid,.bottom-grid,.embed-grid{grid-template-columns:1fr}}
@media(max-width:780px){.layout{grid-template-columns:1fr}.sidebar{position:static;height:auto;border-right:0;border-bottom:1px solid var(--line)}.main{padding:0 18px 34px}.fields,.guild-grid,.cat-status-grid,.quick-grid{grid-template-columns:1fr 1fr}.hero-banner{flex-direction:column}}
</style></head>
<body>
<div class="space-bg" aria-hidden="true"></div>
<div class="space-vignette" aria-hidden="true"></div>

<div class="layout">
  <aside class="sidebar">
    <a class="brand" href="{{ url_for('index') }}">
      <span class="brand-mark"><span>S</span><img src="/media/logo.jpg" alt="Solis" onerror="this.remove()"></span>
      <span>Solis</span>
    </a>

    <div class="server-control" id="server-control">
      <button class="server-toggle" id="server-toggle" type="button" aria-expanded="false">
        <span class="server-symbol" id="selected-server-icon">◎</span>
        <span class="server-meta"><small>Aktiver Server</small><strong id="selected-server-label">Server auswählen</strong></span>
        <span class="chevron">⌄</span>
      </button>
      <div class="server-menu" id="server-menu" hidden></div>
    </div>

    <div class="sidebar-search" id="sidebar-search-wrap" hidden>
      <input type="search" id="module-search" placeholder="Modul suchen…">
    </div>

    <div id="global-nav-section">
      <div class="nav-section-title">Navigation</div>
      <nav class="nav">
        <button class="nav-btn active" type="button" id="nav-servers-btn"><span class="role-svg-badge" data-role-icon="servers"></span><span>Server wählen</span></button>
      </nav>
    </div>

    <div id="guild-nav-section" hidden>
      <div class="nav-section-title">Allgemein</div>
      <nav class="nav" id="general-nav">
        <button class="nav-btn active" type="button" data-view="overview"><span class="role-svg-badge" data-role-icon="overview"></span><span>Übersicht</span></button>
        <button class="nav-btn" type="button" data-view="setup"><span class="role-svg-badge" data-role-icon="setup"></span><span>Setup & Status</span></button>
      </nav>
      <div id="dynamic-module-nav"></div>
    </div>

    <div class="sidebar-spacer"></div>

    <div class="sidebar-footer">
      <button class="nav-btn" id="sidebar-back-servers" type="button" hidden><span class="role-svg-badge" data-role-icon="back"></span><span>Zurück zu den Servern</span></button>
      {% if logged_in %}<a class="nav-btn" href="{{ url_for('logout') }}"><span class="role-svg-badge" data-role-icon="logout"></span><span>Abmelden</span></a>{% endif %}
      <div class="profile">
        <div class="profile-avatar">{% if logged_in %}{{ username[:1]|upper }}{% else %}S{% endif %}</div>
        <div class="profile-info">
          <div class="profile-name">{% if logged_in %}{{ username }}{% else %}<a href="{{ url_for('login') }}">Mit Discord anmelden</a>{% endif %}</div>
          <div class="profile-sub">Solis Control Center</div>
        </div>
      </div>
    </div>
  </aside>

  <main class="main">
    <header class="topbar">
      <div class="breadcrumb">Workspace <span>/</span> <strong id="breadcrumb-title">Serverauswahl</strong></div>
      <div class="top-right">
        <div class="live"><span class="live-dot"></span><span id="top-status">Live · 5s aktiv</span></div>
      </div>
    </header>

    <div class="content">
      <div class="hero-banner">
        <div class="hero-title-wrap">
          <h1 class="hero-title" id="hero-title">Willkommen bei Solis!</h1>
          <p class="hero-sub" id="hero-sub">Dein Discord Bot & Dashboard</p>
        </div>
        <div class="hero-right">
          <span class="server-pill-badge"><span class="dot"></span><span id="hero-connection-label">Server verbunden</span></span>
          <button class="hero-icon-btn" type="button" id="sync-now-btn" title="Live synchronisieren">
            <svg viewBox="0 0 24 24"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/></svg>
          </button>
          {% if not logged_in %}<a class="button" href="{{ url_for('login') }}">Mit Discord anmelden</a>{% endif %}
        </div>
      </div>

      <section class="panel" id="servers-panel">
        <div class="panel-head">
          <div>
            <h2 class="panel-title">Deine Server</h2>
            <p class="panel-desc">Wähle einen Discord-Server mit Verwaltungsrechten aus.</p>
          </div>
          <span class="kpi-pill" id="guild-count-label"></span>
        </div>
        <p id="guild-message">{% if logged_in %}Server werden geladen…{% else %}Melde dich mit Discord an, um deine Server zu sehen.{% endif %}</p>
        <div class="guild-grid" id="guild-grid"></div>
      </section>

      <section id="overview-panel" hidden>
        <div class="kpi-strip">
          <div class="stat-box">
            <div class="stat-top">
              <div class="stat-icon" data-role-icon="servers"></div>
              <div>
                <div class="stat-num" id="kpi-channels">—</div>
                <div class="stat-sub-row">
                  <span class="stat-label">Kanäle</span>
                  <span class="pct-neutral" id="kpi-cat-badge">0 Kat.</span>
                </div>
              </div>
            </div>
          </div>

          <div class="stat-box">
            <div class="stat-top">
              <div class="stat-icon" data-role-icon="members"></div>
              <div>
                <div class="stat-num" id="kpi-members">—</div>
                <div class="stat-sub-row">
                  <span class="stat-label">Mitglieder</span>
                  <span class="pct-up" id="kpi-join-pct">0.0% Join</span>
                </div>
              </div>
            </div>
          </div>

          <div class="stat-box">
            <div class="stat-top">
              <div class="stat-icon" data-role-icon="roles"></div>
              <div>
                <div class="stat-num" id="kpi-roles">—</div>
                <div class="stat-sub-row">
                  <span class="stat-label">Rollen</span>
                  <span class="pct-down" id="kpi-leave-pct">0.0% Leave</span>
                </div>
              </div>
            </div>
          </div>

          <div class="stat-box accent-card">
            <div class="stat-top">
              <div class="stat-icon" data-role-icon="bot"></div>
              <div>
                <div class="stat-num" id="kpi-modules-ratio">0/10</div>
                <div class="stat-sub-row">
                  <span class="stat-label">Module aktiv</span>
                  <span class="pct-up" id="kpi-bot-state">Online</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div class="mid-grid">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title"><span class="role-svg-badge" data-role-icon="stats"></span><span>Server-Statistiken</span></h2>
              <select class="range-select" id="chart-range-select">
                <option value="7d" selected>Letzte 7 Tage</option>
                <option value="14d">Letzte 14 Tage</option>
                <option value="30d">Letzte 30 Tage</option>
              </select>
            </div>
            <div class="chart-wrap">
              <canvas id="stats-line-canvas"></canvas>
            </div>
          </div>

          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title"><span class="role-svg-badge" data-role-icon="embed"></span><span>Aktive Module & Befehle</span></h2>
            </div>
            <div class="cmd-list" id="active-commands-list"></div>
          </div>
        </div>

        <div class="bottom-grid">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title"><span class="role-svg-badge" data-role-icon="news"></span><span>Neuigkeiten</span></h2>
              <button class="news-link" type="button" id="overview-open-modules-btn" style="background:none;border:0;cursor:pointer">Module öffnen →</button>
            </div>
            <div class="news-item">
              <div style="display:flex;gap:11px;align-items:flex-start">
                <span class="news-dot"></span>
                <div>
                  <div class="news-title" id="news-headline">Solis Live-Dashboard aktiv</div>
                  <div class="news-desc" id="news-detail">Synchronisiert Kanäle, Rollen, Join/Leave-Prozente und Modul-Status alle 5 Sekunden.</div>
                </div>
              </div>
              <span class="news-date">21.11.2026</span>
            </div>
          </div>

          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title"><span class="role-svg-badge" data-role-icon="setup"></span><span>Schnellzugriff</span></h2>
            </div>
            <div class="quick-grid">
              <button class="quick-btn" type="button" data-quick="welcome">
                <svg viewBox="0 0 24 24"><path d="M18 11V6a2 2 0 0 0-2-2v0a2 2 0 0 0-2 2v0"/><path d="M14 10V4a2 2 0 0 0-2-2v0a2 2 0 0 0-2 2v2"/><path d="M10 10.5V6a2 2 0 0 0-2-2v0a2 2 0 0 0-2 2v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15"/></svg>
                <span>Willkommen</span>
              </button>
              <button class="quick-btn" type="button" data-quick="moderation">
                <svg viewBox="0 0 24 24"><path d="m14.5 12.5-8 8a2.119 2.119 0 1 1-3-3l8-8"/><path d="m16 16 6-6"/><path d="m8 8 6-6"/></svg>
                <span>Moderation</span>
              </button>
              <button class="quick-btn" type="button" data-quick="tickets">
                <svg viewBox="0 0 24 24"><path d="M2 9a3 3 0 0 1 0 6v2a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-2a3 3 0 0 1 0-6V7a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z"/></svg>
                <span>Tickets</span>
              </button>
              <button class="quick-btn" type="button" data-quick="setup">
                <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
                <span>Setup</span>
              </button>
            </div>
          </div>
        </div>

        <div class="panel">
          <div class="panel-head">
            <div>
              <h2 class="panel-title">Modul-Fortschritt nach Kategorie</h2>
              <p class="panel-desc" id="module-status-summary">0 von 10 Modulen aktiv eingerichtet</p>
            </div>
            <button class="button secondary" type="button" id="overview-manage-btn">Alle Module verwalten</button>
          </div>
          <div class="progress-track"><div class="progress-fill" id="module-progress-bar" style="width:0%"></div></div>
          <div class="cat-status-grid" id="category-status-grid"></div>
        </div>
      </section>

      <section id="setup-panel" hidden>
        <div class="panel">
          <div class="panel-head">
            <div>
              <h2 class="panel-title">System- & Verbindungsstatus</h2>
              <p class="panel-desc">Überprüfe OAuth-Anmeldung, Sitzung und Bot-Berechtigungen.</p>
            </div>
            <button class="button secondary" type="button" id="setup-sync-now-btn">Jetzt synchronisieren</button>
          </div>
          <div class="status-pills">
            <span class="pill-tag"><i class="pill-dot" id="oauth-bullet"></i><span id="oauth-detail">OAuth Prüfung…</span></span>
            <span class="pill-tag"><i class="pill-dot warn" id="session-bullet"></i><span id="session-detail">Sitzung Prüfung…</span></span>
            <span class="pill-tag"><i class="pill-dot warn" id="guild-bullet"></i><span id="guild-detail">Server Wartet…</span></span>
          </div>
        </div>
        <div class="panel">
          <div class="panel-head">
            <div>
              <h2 class="panel-title">Server-ID & Schnellinfo</h2>
              <p class="panel-desc">Technische Daten des aktuell ausgewählten Discord-Servers.</p>
            </div>
          </div>
          <div class="fields">
            <div class="field"><label>Server-Name</label><input id="setup-guild-name" type="text" readonly></div>
            <div class="field"><label>Server-ID</label><input id="setup-guild-id" type="text" readonly></div>
          </div>
        </div>
      </section>

      <section class="panel" id="module-panel" hidden>
        <div class="panel-head">
          <div class="panel-title-wrap">
            <span class="role-svg-badge lg" id="module-header-icon"></span>
            <div>
              <h2 class="panel-title" id="module-title">Modul</h2>
              <p class="panel-desc" id="module-description">Einstellungen für diesen Server anpassen.</p>
            </div>
          </div>
        </div>
        <form id="guild-settings">
          {% for group in field_groups %}
          <section class="module-fields" data-module="{{ group['id'] }}" hidden>
            <div class="fields">
              {% for key,label,kind in group['fields'] %}
              <div class="field {% if kind == 'textarea' %}full{% endif %}">
                <label for="{{ key }}">{{ label }}</label>
                {% if kind == 'channel' %}
                  <div class="ch-picker" data-field="{{ key }}">
                    <input type="hidden" id="{{ key }}" name="{{ key }}" value="">
                    <button type="button" class="ch-trigger empty" aria-expanded="false">
                      <span class="ch-trigger-left">
                        <span class="ch-hash">#</span>
                        <span class="ch-name">Kanal auswählen…</span>
                      </span>
                      <span class="ch-cat-badge" hidden></span>
                      <span class="ch-arrow">▾</span>
                    </button>
                    <div class="ch-dropdown" hidden>
                      <div class="ch-search-box"><input type="search" class="ch-search" placeholder="Kanal suchen…"></div>
                      <div class="ch-list"></div>
                    </div>
                  </div>
                {% elif kind == 'role' %}
                  <div class="role-picker" data-field="{{ key }}">
                    <input type="hidden" id="{{ key }}" name="{{ key }}" value="">
                    <button type="button" class="role-trigger empty" aria-expanded="false">
                      <span class="role-trigger-left">
                        <span class="role-dot"></span>
                        <span class="role-name">Rolle auswählen…</span>
                      </span>
                      <span class="role-arrow">▾</span>
                    </button>
                    <div class="role-dropdown" hidden>
                      <div class="role-search-box"><input type="search" class="role-search" placeholder="Rolle suchen…"></div>
                      <div class="role-list"></div>
                    </div>
                  </div>
                {% elif kind == 'toggle' %}
                  <select id="{{ key }}" name="{{ key }}"><option value="0">Deaktiviert</option><option value="1">Aktiviert</option></select>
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

            <div class="embed-builder-wrap" data-embed-module="{{ group['id'] }}" data-module-title="{{ group['title'] }}">
              <div class="embed-builder-head">
                <div class="embed-builder-title">
                  <span class="role-svg-badge" data-role-icon="embed"></span>
                  <span>Discord Nachrichten & Embed Editor</span>
                  <span class="embed-badge">Live Vorschau</span>
                </div>
                <div class="embed-actions-top">
                  <label class="embed-toggle-row">
                    <input type="checkbox" class="eb-enabled" checked>
                    <span>Als Embed senden</span>
                  </label>
                  <button type="button" class="button send-btn send-embed-btn">Embed schicken</button>
                </div>
              </div>

              <div class="embed-grid">
                <div class="embed-form-card">
                  <div class="embed-field">
                    <label>Nachricht über dem Embed (Content)</label>
                    <textarea class="eb-content" placeholder="z. B. Hey {user}, willkommen auf {server}!"></textarea>
                    <div class="var-chips" style="margin-top:6px">
                      <button type="button" class="var-chip" data-var="{user}">+ {user}</button>
                      <button type="button" class="var-chip" data-var="{server}">+ {server}</button>
                      <button type="button" class="var-chip" data-var="{memberCount}">+ {memberCount}</button>
                    </div>
                  </div>

                  <div class="embed-row-2">
                    <div class="embed-field">
                      <label>Embed Titel</label>
                      <input type="text" class="eb-title" placeholder="z. B. {{ group['title'] }} Info">
                    </div>
                    <div class="embed-field">
                      <label>Akzentfarbe</label>
                      <div class="color-input-wrap">
                        <input type="color" class="eb-color" value="#22d3ee">
                        <span class="eb-color-hex">#22D3EE</span>
                      </div>
                    </div>
                  </div>

                  <div class="embed-field">
                    <label>Embed Beschreibung</label>
                    <textarea class="eb-desc" placeholder="Beschreibe hier den Text, der in der Discord-Karte erscheint…"></textarea>
                  </div>

                  <div class="embed-row-2" style="grid-template-columns:1fr 1fr">
                    <div class="embed-field">
                      <label>Footer Text</label>
                      <input type="text" class="eb-footer" placeholder="Leer lassen für keinen Footer">
                    </div>
                    <div class="embed-field">
                      <label>Thumbnail / Bild URL (Optional)</label>
                      <input type="text" class="eb-image" placeholder="https://…">
                    </div>
                  </div>
                </div>

                <div class="dc-preview-box">
                  <div class="dc-preview-label">
                    <span>DISCORD VORSCHAU</span>
                    <span class="dc-preview-channel">#vorschau</span>
                  </div>
                  <div class="dc-msg">
                    <div class="dc-avatar"><span>S</span><img src="/media/logo.jpg" alt="Solis" onerror="this.remove()"></div>
                    <div class="dc-body">
                      <div class="dc-header">
                        <span class="dc-bot-name">Solis</span>
                        <span class="dc-bot-tag">APP</span>
                        <span class="dc-time">Heute</span>
                      </div>
                      <div class="dc-content" hidden></div>
                      <div class="dc-embed">
                        <div class="dc-embed-inner">
                          <div class="dc-embed-author">
                            <span class="dc-embed-author-icon" data-embed-role-icon="{{ group['icon'] }}"></span>
                            <span class="dc-embed-author-text">{{ group['title'] }}</span>
                          </div>
                          <div class="dc-embed-title" hidden></div>
                          <div class="dc-embed-desc"></div>
                          <img class="dc-embed-image" alt="" hidden>
                          <div class="dc-embed-footer" hidden></div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </section>
          {% endfor %}
          <div class="save-row">
            <span id="save-message" role="status">Änderungen werden erst nach dem Speichern übernommen.</span>
            <button class="button" type="submit">Einstellungen speichern</button>
          </div>
        </form>
      </section>
    </div>
  </main>
</div>
<div class="toast" id="toast" role="status" aria-live="polite"></div>

<script>
const FIELD_GROUPS={{ field_groups_json|safe }};
const CURRENT_USER={{ (username if logged_in else "Gast")|tojson }};
const LOGGED_IN={{ 'true' if logged_in else 'false' }};
const DEFAULT_CHANNEL_FIELDS=['mod_log_channel_id','welcome_channel_id','leave_channel_id','honeypot_channel_id','captcha_channel_id','afk_channel_id','suggestion_channel_id','application_channel_id','giveaway_channel_id','feedback_channel_id','stats_channel_id','backup_channel_id','team_history_channel_id'];
const DEFAULT_ROLE_FIELDS=['support_ping_role_id','ticket_support_role_id','verification_role_id','autorole_id','voice_role_id'];
const MODULE_PRIMARY_CHANNEL={welcome:'welcome_channel_id',support:'feedback_channel_id',tickets:null,moderation:'mod_log_channel_id',verification:'captcha_channel_id',private:'team_history_channel_id',stats:'stats_channel_id',rewards:null,news:'application_channel_id',backup:'backup_channel_id'};

const CUSTOM_ROLE_SVGS={
  welcome:'<svg viewBox="0 0 24 24"><path d="M18 11V6a2 2 0 0 0-2-2v0a2 2 0 0 0-2 2v0"/><path d="M14 10V4a2 2 0 0 0-2-2v0a2 2 0 0 0-2 2v2"/><path d="M10 10.5V6a2 2 0 0 0-2-2v0a2 2 0 0 0-2 2v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15"/></svg>',
  support:'<svg viewBox="0 0 24 24"><path d="M3 18v-6a9 9 0 0 1 18 0v6"/><path d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3z"/><path d="M3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z"/></svg>',
  tickets:'<svg viewBox="0 0 24 24"><path d="M2 9a3 3 0 0 1 0 6v2a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-2a3 3 0 0 1 0-6V7a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z"/><path d="M13 5v2"/><path d="M13 17v2"/><path d="M13 11v2"/></svg>',
  moderation:'<svg viewBox="0 0 24 24"><path d="m14.5 12.5-8 8a2.119 2.119 0 1 1-3-3l8-8"/><path d="m16 16 6-6"/><path d="m8 8 6-6"/><path d="m9 7 8 8"/><path d="m21 11-8-8"/></svg>',
  verification:'<svg viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>',
  private:'<svg viewBox="0 0 24 24"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>',
  stats:'<svg viewBox="0 0 24 24"><path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/></svg>',
  rewards:'<svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="6"/><path d="M15.477 12.89 17 22l-5-3-5 3 1.523-9.11"/></svg>',
  news:'<svg viewBox="0 0 24 24"><path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2"/><path d="M18 14h-8"/><path d="M15 18h-5"/><path d="M10 6h8v4h-8V6Z"/></svg>',
  backup:'<svg viewBox="0 0 24 24"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14A9 3 0 0 0 21 19V5"/><path d="M3 12A9 3 0 0 0 21 12"/></svg>',
  servers:'<svg viewBox="0 0 24 24"><rect width="20" height="8" x="2" y="2" rx="2" ry="2"/><rect width="20" height="8" x="2" y="14" rx="2" ry="2"/><line x1="6" x2="6.01" y1="6" y2="6"/><line x1="6" x2="6.01" y1="18" y2="18"/></svg>',
  overview:'<svg viewBox="0 0 24 24"><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>',
  setup:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
  members:'<svg viewBox="0 0 24 24"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
  channels:'<svg viewBox="0 0 24 24"><line x1="4" x2="20" y1="9" y2="9"/><line x1="4" x2="20" y1="15" y2="15"/><line x1="10" x2="8" y1="3" y2="21"/><line x1="16" x2="14" y1="3" y2="21"/></svg>',
  roles:'<svg viewBox="0 0 24 24"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
  bot:'<svg viewBox="0 0 24 24"><rect width="18" height="12" x="3" y="8" rx="2"/><path d="M12 2v6"/><circle cx="9" cy="14" r="1"/><circle cx="15" cy="14" r="1"/></svg>',
  embed:'<svg viewBox="0 0 24 24"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>',
  back:'<svg viewBox="0 0 24 24"><path d="m12 19-7-7 7-7"/><path d="M19 12H5"/></svg>',
  logout:'<svg viewBox="0 0 24 24"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" x2="9" y1="12" y2="12"/></svg>',
};

function renderStaticRoleIcons(){
  document.querySelectorAll('[data-role-icon], [data-embed-role-icon]').forEach(el=>{
    const key=el.dataset.roleIcon || el.dataset.embedRoleIcon;
    if(CUSTOM_ROLE_SVGS[key])el.innerHTML=CUSTOM_ROLE_SVGS[key];
  });
}
renderStaticRoleIcons();

const toastEl=document.getElementById('toast');
let toastTimer,guilds=[],guildChannels=[],guildRoles=[],selectedGuild=null,currentSettings={},activeSubView='servers',activeModuleId=null,syncInFlight=false,lastSyncTime=null;
let latestOverviewData={members:0,channels:0,roles:0,categories:0,joins_7d:0,leaves_7d:0,join_pct:'0.0%',leave_pct:'0.0%',bot_in_guild:false};

function toast(msg){toastEl.textContent=msg;toastEl.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>toastEl.classList.remove('show'),3000)}
function statusPill(textId,dotId,text,state='ok'){document.getElementById(textId).textContent=text;document.getElementById(dotId).className='pill-dot'+(state==='ok'?'':` ${state}`)}
async function api(url,options={}){
  const merged={cache:'no-store',...options};
  const r=await fetch(url,merged);
  let d={};try{d=await r.json()}catch{}
  if(!r.ok)throw Error(d.error||d.message||`HTTP ${r.status}`);
  return d;
}
function iconUrl(g){return g.icon?`https://cdn.discordapp.com/icons/${g.id}/${g.icon}.png?size=128`:null}

function avatarNode(g){
  const src=iconUrl(g);
  if(src){
    const img=document.createElement('img');img.src=src;img.alt='';
    img.onerror=()=>{const f=document.createElement('div');f.className='guild-avatar';f.textContent=(g.name||'?').slice(0,2).toUpperCase();img.replaceWith(f)};
    return img;
  }
  const f=document.createElement('div');f.className='guild-avatar';f.textContent=(g.name||'?').slice(0,2).toUpperCase();return f;
}

function closeServerMenu(){document.getElementById('server-control').classList.remove('open');document.getElementById('server-menu').hidden=true;document.getElementById('server-toggle').setAttribute('aria-expanded','false')}
function openServerMenu(){const m=document.getElementById('server-menu');m.hidden=!m.hidden;document.getElementById('server-control').classList.toggle('open',!m.hidden);document.getElementById('server-toggle').setAttribute('aria-expanded',String(!m.hidden))}

function closePickers(except=null){
  document.querySelectorAll('.ch-picker, .role-picker').forEach(p=>{
    if(p===except)return;
    p.querySelector('.ch-dropdown, .role-dropdown').hidden=true;
    const trig=p.querySelector('.ch-trigger, .role-trigger');
    trig.classList.remove('open');
    trig.setAttribute('aria-expanded','false');
  });
}

function getTargetChannelIdForModule(moduleId){
  const modSec=document.querySelector(`.module-fields[data-module="${moduleId}"]`);
  if(!modSec)return '';
  const primaryField=MODULE_PRIMARY_CHANNEL[moduleId];
  if(primaryField){
    const inp=modSec.querySelector(`input[name="${primaryField}"]`);
    if(inp && inp.value)return inp.value;
  }
  const anyCh=modSec.querySelector('.ch-picker input[type="hidden"]');
  return anyCh && anyCh.value ? anyCh.value : '';
}

function setChannelPickerValue(picker,channelId){
  const input=picker.querySelector('input[type="hidden"]');
  const trigger=picker.querySelector('.ch-trigger');
  const nameEl=picker.querySelector('.ch-name');
  const badgeEl=picker.querySelector('.ch-cat-badge');
  input.value=channelId||'';

  const found=guildChannels.find(c=>String(c.id)===String(channelId));
  if(found){
    trigger.classList.remove('empty');
    nameEl.textContent=found.name;
    if(found.category){badgeEl.textContent=found.category;badgeEl.hidden=false}else{badgeEl.hidden=true}
  }else if(channelId){
    trigger.classList.remove('empty');
    nameEl.textContent=`Kanal (${channelId})`;
    badgeEl.hidden=true;
  }else{
    trigger.classList.add('empty');
    nameEl.textContent='Kanal auswählen…';
    badgeEl.hidden=true;
  }
  updatePreviewChannelName();
}

function refreshOpenPickers(){
  document.querySelectorAll('.ch-picker').forEach(picker=>{
    setChannelPickerValue(picker,picker.querySelector('input[type="hidden"]').value||'');
    const dd=picker.querySelector('.ch-dropdown');
    if(dd && !dd.hidden){
      renderChannelDropdownList(picker,picker.querySelector('.ch-search').value||'');
    }
  });
  document.querySelectorAll('.role-picker').forEach(picker=>{
    setRolePickerValue(picker,picker.querySelector('input[type="hidden"]').value||'');
    const dd=picker.querySelector('.role-dropdown');
    if(dd && !dd.hidden){
      renderRoleDropdownList(picker,picker.querySelector('.role-search').value||'');
    }
  });
}

function renderChannelDropdownList(picker,query=''){
  const list=picker.querySelector('.ch-list');
  const currentVal=picker.querySelector('input[type="hidden"]').value;
  list.replaceChildren();

  const clearBtn=document.createElement('button');
  clearBtn.type='button';
  clearBtn.className='ch-option ch-clear';
  clearBtn.innerHTML='<span class="ch-option-left"><span class="ch-option-hash">✕</span><span>Kein Kanal festgelegt</span></span>';
  clearBtn.addEventListener('click',()=>{
    setChannelPickerValue(picker,'');
    closePickers();
  });
  list.append(clearBtn);

  const q=query.trim().toLowerCase();
  const filtered=guildChannels.filter(c=>!q || c.name.toLowerCase().includes(q) || (c.category||'').toLowerCase().includes(q));

  if(!filtered.length){
    const empty=document.createElement('div');
    empty.style.cssText='padding:12px;text-align:center;color:var(--muted);font-size:12px';
    empty.textContent=guildChannels.length?'Kein passender Kanal gefunden.':'Keine Textkanäle geladen.';
    list.append(empty);
    return;
  }

  let lastCat=null;
  for(const c of filtered){
    const cat=c.category||'TEXTKANÄLE';
    if(cat!==lastCat){
      lastCat=cat;
      const lbl=document.createElement('div');
      lbl.className='ch-group-label';
      lbl.textContent=cat;
      list.append(lbl);
    }
    const opt=document.createElement('button');
    opt.type='button';
    const isSel=String(c.id)===String(currentVal);
    opt.className='ch-option'+(isSel?' selected':'');
    opt.innerHTML=`<span class="ch-option-left"><span class="ch-option-hash">#</span><span>${c.name}</span></span>${isSel?'<span class="ch-check">✓</span>':''}`;
    opt.addEventListener('click',()=>{
      setChannelPickerValue(picker,c.id);
      renderChannelDropdownList(picker,picker.querySelector('.ch-search').value);
      closePickers();
    });
    list.append(opt);
  }
}

function setRolePickerValue(picker,roleId){
  const input=picker.querySelector('input[type="hidden"]');
  const trigger=picker.querySelector('.role-trigger');
  const nameEl=picker.querySelector('.role-name');
  const dotEl=picker.querySelector('.role-dot');
  input.value=roleId||'';

  const found=guildRoles.find(r=>String(r.id)===String(roleId));
  if(found){
    trigger.classList.remove('empty');
    nameEl.textContent=found.name;
    dotEl.style.background=found.color||'#22d3ee';
  }else if(roleId){
    trigger.classList.remove('empty');
    nameEl.textContent=`Rolle (${roleId})`;
    dotEl.style.background='#22d3ee';
  }else{
    trigger.classList.add('empty');
    nameEl.textContent='Rolle auswählen…';
    dotEl.style.background='';
  }
}

function renderRoleDropdownList(picker,query=''){
  const list=picker.querySelector('.role-list');
  const currentVal=picker.querySelector('input[type="hidden"]').value;
  list.replaceChildren();

  const clearBtn=document.createElement('button');
  clearBtn.type='button';
  clearBtn.className='role-option ch-clear';
  clearBtn.innerHTML='<span class="role-option-left"><span class="ch-option-hash">✕</span><span>Keine Rolle festgelegt</span></span>';
  clearBtn.addEventListener('click',()=>{
    setRolePickerValue(picker,'');
    closePickers();
  });
  list.append(clearBtn);

  const q=query.trim().toLowerCase();
  const filtered=guildRoles.filter(r=>!q || r.name.toLowerCase().includes(q));

  if(!filtered.length){
    const empty=document.createElement('div');
    empty.style.cssText='padding:12px;text-align:center;color:var(--muted);font-size:12px';
    empty.textContent=guildRoles.length?'Keine passende Rolle gefunden.':'Keine Serverrollen geladen.';
    list.append(empty);
    return;
  }

  for(const r of filtered){
    const opt=document.createElement('button');
    opt.type='button';
    const isSel=String(r.id)===String(currentVal);
    opt.className='role-option'+(isSel?' selected':'');
    opt.innerHTML=`<span class="role-option-left"><span class="role-dot" style="background:${r.color}"></span><span>${r.name}</span></span>${isSel?'<span class="ch-check">✓</span>':''}`;
    opt.addEventListener('click',()=>{
      setRolePickerValue(picker,r.id);
      renderRoleDropdownList(picker,picker.querySelector('.role-search').value);
      closePickers();
    });
    list.append(opt);
  }
}

document.querySelectorAll('.ch-picker').forEach(picker=>{
  const trigger=picker.querySelector('.ch-trigger');
  const dropdown=picker.querySelector('.ch-dropdown');
  const search=picker.querySelector('.ch-search');
  trigger.addEventListener('click',e=>{
    e.stopPropagation();
    const opening=dropdown.hidden;
    closePickers(picker);
    dropdown.hidden=!opening;
    trigger.classList.toggle('open',opening);
    trigger.setAttribute('aria-expanded',String(opening));
    if(opening){
      search.value='';
      renderChannelDropdownList(picker,'');
      setTimeout(()=>search.focus(),20);
    }
  });
  search.addEventListener('input',()=>renderChannelDropdownList(picker,search.value));
  dropdown.addEventListener('click',e=>e.stopPropagation());
});

document.querySelectorAll('.role-picker').forEach(picker=>{
  const trigger=picker.querySelector('.role-trigger');
  const dropdown=picker.querySelector('.role-dropdown');
  const search=picker.querySelector('.role-search');
  trigger.addEventListener('click',e=>{
    e.stopPropagation();
    const opening=dropdown.hidden;
    closePickers(picker);
    dropdown.hidden=!opening;
    trigger.classList.toggle('open',opening);
    trigger.setAttribute('aria-expanded',String(opening));
    if(opening){
      search.value='';
      renderRoleDropdownList(picker,'');
      setTimeout(()=>search.focus(),20);
    }
  });
  search.addEventListener('input',()=>renderRoleDropdownList(picker,search.value));
  dropdown.addEventListener('click',e=>e.stopPropagation());
});

document.addEventListener('click',e=>{
  if(!document.getElementById('server-control').contains(e.target))closeServerMenu();
  closePickers();
});

function formatDiscordVars(text){
  const srv=selectedGuild?selectedGuild.name:'Dein Server';
  const usr=CURRENT_USER;
  return (text||'')
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
    .replace(/\{user\}/gi,`<span class="dc-mention">@${usr}</span>`)
    .replace(/\{server\}/gi,`<strong>${srv}</strong>`)
    .replace(/\{memberCount\}/gi,String(latestOverviewData.members||'—'));
}

function updatePreviewChannelName(){
  if(!activeModuleId)return;
  const modSec=document.querySelector(`.module-fields[data-module="${activeModuleId}"]`);
  if(!modSec)return;
  const label=modSec.querySelector('.dc-preview-channel');
  if(!label)return;
  const targetId=getTargetChannelIdForModule(activeModuleId);
  const found=targetId?guildChannels.find(c=>String(c.id)===String(targetId)):null;
  label.textContent=found?`#${found.name}`:'#vorschau';
}

function syncEmbedPreview(wrap){
  const enabled=wrap.querySelector('.eb-enabled').checked;
  const content=wrap.querySelector('.eb-content').value;
  const title=wrap.querySelector('.eb-title').value;
  const color=wrap.querySelector('.eb-color').value||'#22d3ee';
  const desc=wrap.querySelector('.eb-desc').value;
  const footer=wrap.querySelector('.eb-footer').value;
  const image=wrap.querySelector('.eb-image').value.trim();

  wrap.querySelector('.eb-color-hex').textContent=color.toUpperCase();

  const contentEl=wrap.querySelector('.dc-content');
  if(content.trim()){
    contentEl.hidden=false;
    contentEl.innerHTML=formatDiscordVars(content);
  }else{
    contentEl.hidden=true;
  }

  const embedBox=wrap.querySelector('.dc-embed');
  embedBox.hidden=!enabled;
  embedBox.style.borderColor=color;

  const modId=wrap.dataset.embedModule;
  const group=FIELD_GROUPS.find(g=>g.id===modId);
  const defaultDesc=group?group.description:'Hier erscheint deine konfigurierte Nachricht auf Discord.';

  const titleEl=wrap.querySelector('.dc-embed-title');
  if(title.trim()){
    titleEl.hidden=false;
    titleEl.innerHTML=formatDiscordVars(title.trim());
  }else{
    titleEl.hidden=true;
  }

  wrap.querySelector('.dc-embed-desc').innerHTML=formatDiscordVars(desc.trim()||defaultDesc);

  const footerEl=wrap.querySelector('.dc-embed-footer');
  if(footer.trim()){
    footerEl.hidden=false;
    footerEl.textContent=footer.trim();
  }else{
    footerEl.hidden=true;
    footerEl.textContent='';
  }

  const imgEl=wrap.querySelector('.dc-embed-image');
  if(image && (image.startsWith('http://')||image.startsWith('https://'))){
    imgEl.src=image;
    imgEl.hidden=false;
    imgEl.onerror=()=>{imgEl.hidden=true};
  }else{
    imgEl.hidden=true;
  }
}

document.querySelectorAll('.embed-builder-wrap').forEach(wrap=>{
  wrap.querySelectorAll('input,textarea').forEach(inp=>{
    inp.addEventListener('input',()=>syncEmbedPreview(wrap));
    inp.addEventListener('change',()=>syncEmbedPreview(wrap));
  });
  wrap.querySelectorAll('.var-chip').forEach(chip=>{
    chip.addEventListener('click',()=>{
      const target=wrap.querySelector('.eb-desc')||wrap.querySelector('.eb-content');
      target.value+=(target.value&&!target.value.endsWith(' ')?' ':'')+chip.dataset.var;
      syncEmbedPreview(wrap);
      target.focus();
    });
  });

  const sendBtn=wrap.querySelector('.send-embed-btn');
  if(sendBtn){
    sendBtn.addEventListener('click',async()=>{
      if(!selectedGuild)return;
      const modId=wrap.dataset.embedModule;
      const targetCh=getTargetChannelIdForModule(modId);
      if(!targetCh){
        toast('Bitte zuerst oben im Modul einen Kanal auswählen.');
        return;
      }
      sendBtn.disabled=true;
      const oldTxt=sendBtn.textContent;
      sendBtn.textContent='Wird gesendet…';
      try{
        await api(`/api/guilds/${encodeURIComponent(selectedGuild.id)}/send-embed`,{
          method:'POST',
          headers:{'Content-Type':'application/json'},
          body:JSON.stringify({
            channel_id:targetCh,
            module_id:modId,
            module_title:wrap.dataset.moduleTitle||modId,
            enabled:wrap.querySelector('.eb-enabled').checked?1:0,
            content:wrap.querySelector('.eb-content').value,
            title:wrap.querySelector('.eb-title').value,
            color:wrap.querySelector('.eb-color').value,
            description:wrap.querySelector('.eb-desc').value,
            footer:wrap.querySelector('.eb-footer').value,
            image:wrap.querySelector('.eb-image').value,
          }),
        });
        toast('Embed direkt auf Discord geschickt.');
      }catch(err){
        toast('Senden fehlgeschlagen: '+err.message);
      }finally{
        sendBtn.disabled=false;
        sendBtn.textContent=oldTxt;
      }
    });
  }

  syncEmbedPreview(wrap);
});

function collectModuleEmbeds(){
  const out={};
  document.querySelectorAll('.embed-builder-wrap').forEach(wrap=>{
    const id=wrap.dataset.embedModule;
    out[id]={
      enabled:wrap.querySelector('.eb-enabled').checked?1:0,
      content:wrap.querySelector('.eb-content').value,
      title:wrap.querySelector('.eb-title').value,
      color:wrap.querySelector('.eb-color').value,
      description:wrap.querySelector('.eb-desc').value,
      footer:wrap.querySelector('.eb-footer').value,
      image:wrap.querySelector('.eb-image').value,
    };
  });
  return out;
}

function applyModuleEmbeds(raw){
  let parsed={};
  try{parsed=typeof raw==='string'?JSON.parse(raw||'{}'):(raw||{})}catch{}
  document.querySelectorAll('.embed-builder-wrap').forEach(wrap=>{
    const id=wrap.dataset.embedModule;
    const d=parsed[id]||{};
    wrap.querySelector('.eb-enabled').checked=d.enabled!==undefined?Boolean(Number(d.enabled)):true;
    wrap.querySelector('.eb-content').value=d.content||'';
    wrap.querySelector('.eb-title').value=d.title||'';
    wrap.querySelector('.eb-color').value=d.color||'#22d3ee';
    wrap.querySelector('.eb-desc').value=d.description||'';
    wrap.querySelector('.eb-footer').value=d.footer||'';
    wrap.querySelector('.eb-image').value=d.image||'';
    syncEmbedPreview(wrap);
  });
}

function isModuleConfigured(group,settings){
  return group.fields.some(([key,,kind])=>{
    const val=settings[key];
    if(kind==='toggle')return Number(val)===1;
    if(kind==='channel'||kind==='role'||kind==='text')return Boolean(val&&String(val).trim());
    return false;
  });
}

function renderSidebarModules(filterText=''){
  const container=document.getElementById('dynamic-module-nav');
  container.replaceChildren();
  const q=filterText.trim().toLowerCase();
  const categories=[...new Set(FIELD_GROUPS.map(g=>g.category||'MODULE'))];

  for(const cat of categories){
    const groups=FIELD_GROUPS.filter(g=>(g.category||'MODULE')===cat && (!q || g.title.toLowerCase().includes(q)));
    if(!groups.length)continue;
    const title=document.createElement('div');
    title.className='nav-section-title';
    title.textContent=cat;
    container.append(title);

    const nav=document.createElement('nav');
    nav.className='nav';
    for(const g of groups){
      const btn=document.createElement('button');
      btn.type='button';
      btn.className='nav-btn'+(activeSubView==='module'&&activeModuleId===g.id?' active':'');
      const svgMarkup=CUSTOM_ROLE_SVGS[g.icon]||CUSTOM_ROLE_SVGS.overview;
      btn.innerHTML=`<span class="role-svg-badge">${svgMarkup}</span><span>${g.title}</span>${isModuleConfigured(g,currentSettings)?'<span class="nav-badge" title="Aktiv"></span>':''}`;
      btn.addEventListener('click',()=>switchSubView('module',g.id));
      nav.append(btn);
    }
    container.append(nav);
  }
}

function renderActiveCommandsBars(){
  const list=document.getElementById('active-commands-list');
  list.replaceChildren();
  const items=[
    {label:'/welcome', active:Boolean(currentSettings.welcome_channel_id), pct:currentSettings.welcome_channel_id?92:25},
    {label:'/modlog', active:Boolean(currentSettings.mod_log_channel_id), pct:currentSettings.mod_log_channel_id?84:20},
    {label:'/spam', active:Number(currentSettings.spam_enabled)===1, pct:Number(currentSettings.spam_enabled)===1?76:15},
    {label:'/tickets', active:Number(currentSettings.tickets_enabled)===1, pct:Number(currentSettings.tickets_enabled)===1?68:15},
    {label:'/backup', active:Number(currentSettings.backup_enabled)===1, pct:Number(currentSettings.backup_enabled)===1?60:12},
  ];
  for(const it of items){
    const row=document.createElement('div');
    row.className='cmd-row';
    row.innerHTML=`
      <span class="cmd-name">${it.label}</span>
      <div class="cmd-track"><div class="cmd-fill" style="width:${it.pct}%"></div></div>
      <span class="cmd-val">${it.active?'Aktiv':'Aus'}</span>
    `;
    list.append(row);
  }
}

function drawStatsLineChart(){
  const canvas=document.getElementById('stats-line-canvas');
  if(!canvas)return;
  const dpr=window.devicePixelRatio||1;
  const rect=canvas.getBoundingClientRect();
  const w=Math.max(260,rect.width||500);
  const h=Math.max(150,rect.height||200);
  canvas.width=Math.round(w*dpr);
  canvas.height=Math.round(h*dpr);
  const ctx=canvas.getContext('2d');
  ctx.scale(dpr,dpr);
  ctx.clearRect(0,0,w,h);

  const range=document.getElementById('chart-range-select').value;
  const baseVal=Number(latestOverviewData.members)||12;
  const labels7=['Mo','Di','Mi','Do','Fr','Sa','So'];
  const labels=range==='7d'?labels7:Array.from({length:range==='14d'?14:30},(_,i)=>`T${i+1}`);
  const mults=[0.78,0.86,0.82,0.92,1.04,0.96,1.0];
  const values=labels.map((_,i)=>{
    const m=mults[i%mults.length];
    return Math.max(1,Math.round(baseVal*m));
  });
  const maxVal=Math.max(...values,5);

  const padL=36,padR=14,padT=14,padB=26;
  const plotW=w-padL-padR;
  const plotH=h-padT-padB;

  ctx.strokeStyle='rgba(139,178,190,0.14)';
  ctx.lineWidth=1;
  for(let g=0;g<=3;g++){
    const y=padT+(plotH/3)*g;
    ctx.beginPath();ctx.moveTo(padL,y);ctx.lineTo(w-padR,y);ctx.stroke();
  }

  const pts=values.map((v,i)=>{
    const x=padL+(labels.length>1?(i/(labels.length-1))*plotW:plotW/2);
    const y=padT+plotH-(v/maxVal)*plotH;
    return {x,y,v,lbl:labels[i]};
  });

  const grad=ctx.createLinearGradient(0,padT,0,padT+plotH);
  grad.addColorStop(0,'rgba(34,211,238,0.34)');
  grad.addColorStop(1,'rgba(34,211,238,0.0)');
  ctx.beginPath();
  pts.forEach((p,i)=>i===0?ctx.moveTo(p.x,p.y):ctx.lineTo(p.x,p.y));
  ctx.lineTo(pts[pts.length-1].x,padT+plotH);
  ctx.lineTo(pts[0].x,padT+plotH);
  ctx.closePath();
  ctx.fillStyle=grad;
  ctx.fill();

  ctx.strokeStyle='#22d3ee';
  ctx.lineWidth=2.4;
  ctx.beginPath();
  pts.forEach((p,i)=>i===0?ctx.moveTo(p.x,p.y):ctx.lineTo(p.x,p.y));
  ctx.stroke();

  ctx.fillStyle='#8bb2be';
  ctx.font='10.5px Inter,sans-serif';
  ctx.textAlign='center';
  const step=Math.max(1,Math.floor(pts.length/7));
  pts.forEach((p,i)=>{
    if(i%step===0 || i===pts.length-1){
      ctx.fillText(p.lbl,p.x,h-8);
    }
    ctx.beginPath();
    ctx.arc(p.x,p.y,3,0,Math.PI*2);
    ctx.fillStyle='#67e8f9';
    ctx.fill();
    ctx.fillStyle='#8bb2be';
  });
}

function updateOverviewStats(){
  let configuredCount=0;
  const catMap={};
  for(const g of FIELD_GROUPS){
    const cat=g.category||'SONSTIGES';
    if(!catMap[cat])catMap[cat]={total:0,active:0};
    catMap[cat].total++;
    if(isModuleConfigured(g,currentSettings)){
      configuredCount++;
      catMap[cat].active++;
    }
  }
  const pct=Math.round((configuredCount/FIELD_GROUPS.length)*100);
  document.getElementById('kpi-modules-ratio').textContent=`${configuredCount}/${FIELD_GROUPS.length}`;
  document.getElementById('module-status-summary').textContent=`${configuredCount} von ${FIELD_GROUPS.length} Modulen aktiv eingerichtet`;
  document.getElementById('module-progress-bar').style.width=`${pct}%`;

  const grid=document.getElementById('category-status-grid');
  grid.replaceChildren();
  for(const [cat,info] of Object.entries(catMap)){
    const div=document.createElement('div');
    div.className='cat-pill';
    div.innerHTML=`<span>${cat}</span><strong>${info.active}/${info.total}</strong>`;
    grid.append(div);
  }
  renderActiveCommandsBars();
  drawStatsLineChart();
}

function applyGuildMetaToActiveUI(name,icon){
  if(!selectedGuild)return;
  if(name)selectedGuild.name=name;
  if(icon!==undefined)selectedGuild.icon=icon;

  const listMatch=guilds.find(x=>String(x.id)===String(selectedGuild.id));
  if(listMatch){
    if(name)listMatch.name=name;
    if(icon!==undefined)listMatch.icon=icon;
    renderGuildChoices();
  }

  document.getElementById('selected-server-label').textContent=selectedGuild.name;
  const iconBox=document.getElementById('selected-server-icon');
  const src=iconUrl(selectedGuild);
  iconBox.innerHTML=src?`<img src="${src}" alt="">`:(selectedGuild.name||'?').slice(0,2).toUpperCase();
  document.getElementById('setup-guild-name').value=selectedGuild.name;

  if(activeSubView==='overview' || activeSubView==='setup' || activeSubView==='module'){
    document.getElementById('hero-sub').textContent=`${selectedGuild.name} · Discord Bot & Dashboard`;
  }
  if(activeSubView==='module' && activeModuleId){
    const wrap=document.querySelector(`.module-fields[data-module="${activeModuleId}"] .embed-builder-wrap`);
    if(wrap)syncEmbedPreview(wrap);
  }
}

function switchSubView(view,moduleId=null){
  activeSubView=view;
  activeModuleId=moduleId;

  document.getElementById('servers-panel').hidden=view!=='servers';
  document.getElementById('overview-panel').hidden=view!=='overview';
  document.getElementById('setup-panel').hidden=view!=='setup';
  document.getElementById('module-panel').hidden=view!=='module';

  document.querySelectorAll('#general-nav .nav-btn').forEach(b=>b.classList.toggle('active',b.dataset.view===view));
  renderSidebarModules(document.getElementById('module-search').value);

  if(view==='servers'){
    document.getElementById('hero-title').textContent='Willkommen bei Solis!';
    document.getElementById('hero-sub').textContent=`Dein Discord Bot & Dashboard · ${guilds.length} Server verfügbar`;
    document.getElementById('breadcrumb-title').textContent='Serverauswahl';
  } else if(view==='overview' && selectedGuild){
    document.getElementById('hero-title').textContent='Willkommen bei Solis!';
    document.getElementById('hero-sub').textContent=`${selectedGuild.name} · Dein Discord Bot & Dashboard`;
    document.getElementById('breadcrumb-title').textContent='Übersicht';
    drawStatsLineChart();
  } else if(view==='setup' && selectedGuild){
    document.getElementById('hero-title').textContent='Setup & Systemstatus';
    document.getElementById('hero-sub').textContent=`${selectedGuild.name} · Verbindung & Server-ID`;
    document.getElementById('breadcrumb-title').textContent='Setup';
  } else if(view==='module' && moduleId){
    const group=FIELD_GROUPS.find(g=>g.id===moduleId);
    if(!group)return;
    document.getElementById('hero-title').textContent=group.title;
    document.getElementById('hero-sub').textContent=group.description;
    document.getElementById('breadcrumb-title').textContent=group.title;
    document.getElementById('module-header-icon').innerHTML=CUSTOM_ROLE_SVGS[group.icon]||CUSTOM_ROLE_SVGS.overview;
    document.getElementById('module-title').textContent=group.title;
    document.getElementById('module-description').textContent=group.description;
    document.querySelectorAll('.module-fields').forEach(s=>s.hidden=s.dataset.module!==moduleId);
    const activeWrap=document.querySelector(`.module-fields[data-module="${moduleId}"] .embed-builder-wrap`);
    if(activeWrap)syncEmbedPreview(activeWrap);
    updatePreviewChannelName();
  }
}

function chooseGuild(g){
  selectedGuild=g;
  document.getElementById('selected-server-label').textContent=g.name;
  const iconBox=document.getElementById('selected-server-icon');
  const src=iconUrl(g);
  iconBox.innerHTML=src?`<img src="${src}" alt="">`:(g.name||'?').slice(0,2).toUpperCase();

  document.getElementById('setup-guild-name').value=g.name;
  document.getElementById('setup-guild-id').value=g.id;

  document.getElementById('global-nav-section').hidden=true;
  document.getElementById('guild-nav-section').hidden=false;
  document.getElementById('sidebar-search-wrap').hidden=false;
  document.getElementById('sidebar-back-servers').hidden=false;

  closeServerMenu();
  switchSubView('overview');
  loadSettings(g.id);
  loadOverview(g.id);
}

function showServers(){
  selectedGuild=null;
  document.getElementById('selected-server-label').textContent='Server auswählen';
  document.getElementById('selected-server-icon').textContent='◎';
  document.getElementById('global-nav-section').hidden=false;
  document.getElementById('guild-nav-section').hidden=true;
  document.getElementById('sidebar-search-wrap').hidden=true;
  document.getElementById('sidebar-back-servers').hidden=true;
  switchSubView('servers');
  if(LOGGED_IN)loadGuilds();
}

function renderGuildChoices(){
  const grid=document.getElementById('guild-grid');
  const menu=document.getElementById('server-menu');
  grid.replaceChildren();menu.replaceChildren();
  document.getElementById('guild-count-label').textContent=`${guilds.length} Server`;

  if(!guilds.length){
    const empty=document.createElement('div');empty.className='guild-placeholder';
    empty.textContent='Keine Server mit den erforderlichen Berechtigungen gefunden.';
    grid.append(empty);return;
  }
  for(const g of guilds){
    const card=document.createElement('button');card.type='button';card.className='guild-card';
    card.append(avatarNode(g));
    const name=document.createElement('span');name.className='guild-name';name.textContent=g.name;card.append(name);
    if(g.configured){const badge=document.createElement('span');badge.className='guild-status';badge.textContent='Eingerichtet';card.append(badge)}
    card.addEventListener('click',()=>chooseGuild(g));
    grid.append(card);

    const opt=document.createElement('button');opt.type='button';opt.className='server-option';
    opt.append(avatarNode(g));
    const lbl=document.createElement('span');lbl.textContent=g.name;opt.append(lbl);
    opt.addEventListener('click',()=>chooseGuild(g));
    menu.append(opt);
  }
}

function updateLiveStatusLabel(state='live'){
  const el=document.getElementById('top-status');
  const dot=document.querySelector('.live-dot');
  if(!el)return;
  if(!LOGGED_IN){
    el.textContent='Nicht angemeldet';
    if(dot)dot.style.background='var(--yellow)';
    return;
  }
  if(state==='syncing'){
    el.textContent='Live · synchronisiert…';
    if(dot)dot.style.background='var(--accent)';
    return;
  }
  if(dot)dot.style.background='var(--green)';
  if(!lastSyncTime){
    el.textContent='Live · 5s aktiv';
    return;
  }
  const secAgo=Math.max(0,Math.floor((Date.now()-lastSyncTime)/1000));
  el.textContent=secAgo<=1?'Live · 5s (aktuell)':`Live · 5s (vor ${secAgo}s)`;
}

async function loadAuth(){
  try{
    const d=await api('/api/auth-status');
    statusPill('oauth-detail','oauth-bullet',d.oauth_client_configured?'OAuth Verbunden':'OAuth Fehlt',d.oauth_client_configured?'ok':'bad');
    statusPill('session-detail','session-bullet',d.authenticated?'Sitzung Aktiv':'Nicht angemeldet',d.authenticated?'ok':'warn');
  }catch(e){
    statusPill('oauth-detail','oauth-bullet','Nicht erreichbar','bad');
  }
  updateLiveStatusLabel();
}

async function loadGuilds(){
  try{
    const data=await api('/api/guilds');
    guilds=data.guilds||[];
    renderGuildChoices();
    if(activeSubView==='servers'){
      document.getElementById('hero-sub').textContent=`Dein Discord Bot & Dashboard · ${guilds.length} Server verfügbar`;
    }
    document.getElementById('guild-message').textContent=guilds.length?'Klicke auf einen Server, um das Dashboard zu öffnen.':'Keine Server gefunden.';
  }catch(e){
    document.getElementById('guild-message').textContent='Server konnten nicht geladen werden: '+e.message;
  }
}

async function loadOverview(guildId,silent=false){
  if(!silent){
    document.getElementById('kpi-members').textContent='…';
    document.getElementById('kpi-channels').textContent='…';
    document.getElementById('kpi-roles').textContent='…';
  }
  try{
    const d=await api(`/api/guilds/${encodeURIComponent(guildId)}/overview`);
    if(!selectedGuild || String(selectedGuild.id)!==String(guildId))return;
    latestOverviewData=d;
    document.getElementById('kpi-members').textContent=d.members;
    document.getElementById('kpi-channels').textContent=d.channels;
    document.getElementById('kpi-cat-badge').textContent=`${d.categories||0} Kat.`;
    document.getElementById('kpi-roles').textContent=d.roles;
    document.getElementById('kpi-join-pct').textContent=`${d.join_pct||'0.0%'} Join`;
    document.getElementById('kpi-leave-pct').textContent=`${d.leave_pct||'0.0%'} Leave`;
    document.getElementById('kpi-bot-state').textContent=d.bot_in_guild?'Online':'Offline';
    document.getElementById('hero-connection-label').textContent=d.bot_in_guild?'Server verbunden':'Bot nicht verbunden';
    if(d.name || d.icon!==undefined){
      applyGuildMetaToActiveUI(d.name,d.icon);
    }
    drawStatsLineChart();
  }catch(e){
    if(!silent){
      document.getElementById('kpi-members').textContent='—';
      document.getElementById('kpi-channels').textContent='—';
      document.getElementById('kpi-roles').textContent='—';
    }
  }
}

async function refreshChannelsAndRoles(guildId,silent=false){
  try{
    const [channelsData,rolesData]=await Promise.all([
      api(`/api/guilds/${encodeURIComponent(guildId)}/channels`),
      api(`/api/guilds/${encodeURIComponent(guildId)}/roles`)
    ]);
    if(!selectedGuild || String(selectedGuild.id)!==String(guildId))return;
    guildChannels=channelsData.channels||[];
    guildRoles=rolesData.roles||[];
    refreshOpenPickers();
    statusPill('guild-detail','guild-bullet','Server Bereit','ok');
  }catch(e){
    statusPill('guild-detail','guild-bullet','Laden fehlgeschlagen','bad');
    if(!silent)toast('Kanäle/Rollen konnten nicht geladen werden: '+e.message);
  }
}

async function loadSettings(guildId){
  try{
    const [channelsData,rolesData,settingsData]=await Promise.all([
      api(`/api/guilds/${encodeURIComponent(guildId)}/channels`),
      api(`/api/guilds/${encodeURIComponent(guildId)}/roles`),
      api(`/api/guilds/${encodeURIComponent(guildId)}/settings`)
    ]);
    guildChannels=channelsData.channels||[];
    guildRoles=rolesData.roles||[];
    const settings=settingsData.settings||{};
    currentSettings=settings;

    document.querySelectorAll('.ch-picker').forEach(picker=>{
      const key=picker.dataset.field;
      setChannelPickerValue(picker,settings[key]||'');
    });

    document.querySelectorAll('.role-picker').forEach(picker=>{
      const key=picker.dataset.field;
      setRolePickerValue(picker,settings[key]||'');
    });

    document.querySelectorAll('#guild-settings [name]').forEach(el=>{
      if(!DEFAULT_CHANNEL_FIELDS.includes(el.name) && !DEFAULT_ROLE_FIELDS.includes(el.name)){
        el.value=settings[el.name]??'';
      }
    });

    applyModuleEmbeds(settings.module_embeds);
    renderSidebarModules(document.getElementById('module-search').value);
    updateOverviewStats();
    lastSyncTime=Date.now();
    updateLiveStatusLabel('live');
    statusPill('guild-detail','guild-bullet','Server Bereit','ok');
  }catch(e){
    statusPill('guild-detail','guild-bullet','Laden fehlgeschlagen','bad');
    toast('Einstellungen konnten nicht geladen werden: '+e.message);
  }
}

async function syncDiscordNow(notify=false){
  if(!LOGGED_IN){
    updateLiveStatusLabel('logged_out');
    return;
  }
  if(syncInFlight)return;
  syncInFlight=true;
  updateLiveStatusLabel('syncing');

  const safetyTimer=setTimeout(()=>{
    syncInFlight=false;
    updateLiveStatusLabel('live');
  },12000);

  try{
    if(selectedGuild){
      await Promise.all([
        refreshChannelsAndRoles(selectedGuild.id,true),
        loadOverview(selectedGuild.id,true)
      ]);
    }else if(activeSubView==='servers'){
      await loadGuilds();
    }
    lastSyncTime=Date.now();
    if(notify)toast('Discord-Daten live synchronisiert.');
  }catch(e){
    if(notify)toast('Live-Sync fehlgeschlagen: '+e.message);
  }finally{
    clearTimeout(safetyTimer);
    syncInFlight=false;
    updateLiveStatusLabel('live');
  }
}

setInterval(()=>{
  if(document.hidden || !LOGGED_IN)return;
  syncDiscordNow(false);
},5000);

setInterval(()=>{
  if(!document.hidden && LOGGED_IN && !syncInFlight){
    updateLiveStatusLabel('live');
  }
},1000);

document.addEventListener('visibilitychange',()=>{
  if(!document.hidden && LOGGED_IN){
    syncDiscordNow(false);
  }
});

window.addEventListener('resize',()=>drawStatsLineChart());
document.getElementById('chart-range-select').addEventListener('change',()=>drawStatsLineChart());
document.getElementById('sync-now-btn').addEventListener('click',()=>syncDiscordNow(true));
document.getElementById('setup-sync-now-btn').addEventListener('click',()=>syncDiscordNow(true));
document.getElementById('server-toggle').addEventListener('click',openServerMenu);
document.getElementById('sidebar-back-servers').addEventListener('click',showServers);
document.getElementById('nav-servers-btn').addEventListener('click',showServers);
document.getElementById('overview-open-modules-btn').addEventListener('click',()=>switchSubView('module','welcome'));
document.getElementById('overview-manage-btn').addEventListener('click',()=>switchSubView('module','welcome'));
document.querySelectorAll('#general-nav .nav-btn').forEach(b=>b.addEventListener('click',()=>switchSubView(b.dataset.view)));
document.querySelectorAll('.quick-btn[data-quick]').forEach(b=>{
  b.addEventListener('click',()=>{
    const target=b.dataset.quick;
    if(target==='setup')switchSubView('setup');
    else switchSubView('module',target);
  });
});
document.getElementById('module-search').addEventListener('input',e=>renderSidebarModules(e.target.value));

document.getElementById('guild-settings').addEventListener('submit',async e=>{
  e.preventDefault();
  if(!selectedGuild)return;
  const payload=Object.fromEntries(new FormData(e.currentTarget).entries());
  for(const k of ['links_enabled','spam_enabled','raid_enabled','captcha_enabled','voice_xp_enabled','backup_enabled','team_role_changes_enabled','tickets_enabled'])payload[k]=Number(payload[k]||0);
  for(const k of ['spam_limit','spam_window_seconds','raid_join_count','raid_window_seconds','voice_xp_per_minute','backup_interval_hours'])payload[k]=Number(payload[k]||0);
  payload.module_embeds=collectModuleEmbeds();

  const button=e.currentTarget.querySelector('button[type="submit"]');
  button.disabled=true;button.textContent='Wird gespeichert…';
  try{
    const res=await api(`/api/guilds/${encodeURIComponent(selectedGuild.id)}/settings`,{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)
    });
    currentSettings=res.settings||payload;
    renderSidebarModules(document.getElementById('module-search').value);
    updateOverviewStats();
    await syncDiscordNow(false);
    document.getElementById('save-message').textContent='Erfolgreich gespeichert & live synchronisiert.';
    toast('Einstellungen & Embed gespeichert.');
  }catch(err){
    document.getElementById('save-message').textContent='Speichern fehlgeschlagen: '+err.message;
    toast('Speichern fehlgeschlagen.');
  }finally{
    button.disabled=false;button.textContent='Einstellungen speichern';
  }
});

loadAuth();
{% if logged_in %}loadGuilds();{% endif %}
const params=new URLSearchParams(location.search);
if(params.get('login_error'))toast('Discord-Anmeldung fehlgeschlagen. OAuth-Einstellungen prüfen.');
if(params.get('login_success')){toast('Erfolgreich angemeldet.');history.replaceState({},'',location.pathname)}
</script></body></html>"""

if __name__ == "__main__":
    from waitress import serve
    serve(app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))))
