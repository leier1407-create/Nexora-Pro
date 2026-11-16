import os
import secrets
import sqlite3
from functools import wraps
from urllib.parse import urlencode

import requests
from dotenv import load_dotenv
from flask import Flask, abort, jsonify, redirect, render_template_string, request, session, url_for

load_dotenv()

DATABASE_PATH = os.getenv("DATABASE_PATH", "warnings.db")
CLIENT_ID = os.getenv("DISCORD_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("DISCORD_CLIENT_SECRET", "")
REDIRECT_URI = os.getenv("DISCORD_REDIRECT_URI", "http://localhost:5000/callback")
DISCORD_API = "https://discord.com/api/v10"

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=REDIRECT_URI.startswith("https://"),
    PERMANENT_SESSION_LIFETIME=60 * 60 * 12,
)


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
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def manageable_guild(guild_id):
    if not guild_id.isdecimal():
        abort(400, "Ungültige Server-ID.")
    for guild in session.get("guilds", []):
        if guild.get("id") == guild_id:
            permissions = int(guild.get("permissions", "0"))
            # Discord ADMINISTRATOR (0x8) or MANAGE_GUILD (0x20).
            if permissions & 0x8 or permissions & 0x20:
                return
    abort(403, "Du brauchst Administrator- oder Server verwalten-Berechtigung.")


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
    if not session.get("discord_id"):
        return render_template_string(
            """<!doctype html><html lang="de"><meta charset="utf-8"><title>Nexora</title>
            <h1>Nexora Dashboard</h1><p>Bitte mit Discord anmelden, um fortzufahren.</p>
            <a href="{{ url_for('login') }}">Mit Discord anmelden</a></html>"""
        )
    return render_template_string(
        """<!doctype html><html lang="de"><meta charset="utf-8"><title>Nexora Dashboard</title>
        <style>body{font-family:Arial;margin:2rem;background:#0f172a;color:#e2e8f0}.card{background:#111827;padding:1rem;border-radius:12px}a{color:#7dd3fc}</style>
        <h1>Nexora Dashboard</h1><div class="card"><p>Angemeldet als {{ username }}</p>
        <p>Server, die du verwalten kannst: {{ guild_count }}</p><a href="{{ url_for('logout') }}">Abmelden</a></div>
        <p><a href="{{ url_for('list_guilds') }}">Verwaltbare Server-Einstellungen (API)</a></p></html>""",
        username=session.get("username", "Discord User"),
        guild_count=sum(
            1 for g in session.get("guilds", [])
            if int(g.get("permissions", "0")) & (0x8 | 0x20)
        ),
    )


@app.route("/health")
def health_check():
    return jsonify({"ok": True})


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
        return "Discord-Anmeldung wurde abgebrochen.", 400
    code = request.args.get("code")
    state = request.args.get("state", "")
    expected_state = session.pop("oauth_state", "")
    if not code or not expected_state or not secrets.compare_digest(state, expected_state):
        return "Ungültige OAuth-Anfrage. Bitte erneut anmelden.", 400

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
        token_data = token_response.json()
        access_token = token_data["access_token"]
        headers = {"Authorization": f"Bearer {access_token}"}
        user_response = requests.get(f"{DISCORD_API}/users/@me", headers=headers, timeout=15)
        user_response.raise_for_status()
        guild_response = requests.get(f"{DISCORD_API}/users/@me/guilds", headers=headers, timeout=15)
        guild_response.raise_for_status()
    except (requests.RequestException, KeyError, ValueError):
        app.logger.exception("Discord OAuth fehlgeschlagen")
        return "Discord-Anmeldung fehlgeschlagen. Prüfe OAuth-Einstellungen und Redirect-URI.", 502

    user = user_response.json()
    session.clear()
    session.permanent = True
    session["discord_id"] = user["id"]
    session["username"] = user.get("global_name") or user.get("username", "Discord User")
    session["guilds"] = guild_response.json()
    return redirect(url_for("index"))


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
            permitted.append(guild["id"])
    if not permitted:
        return jsonify({"guilds": []})
    placeholders = ",".join("?" for _ in permitted)
    with get_db_connection() as conn:
        rows = conn.execute(
            f"SELECT * FROM guild_settings WHERE guild_id IN ({placeholders}) ORDER BY guild_id",
            permitted,
        ).fetchall()
    return jsonify({"guilds": [dict(row) for row in rows]})


@app.route("/api/guilds/<guild_id>/settings", methods=["GET", "POST"])
@require_login
def guild_settings(guild_id):
    manageable_guild(guild_id)
    with get_db_connection() as conn:
        if request.method == "POST":
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                abort(400, "JSON-Objekt erwartet.")
            defaults = {
                "mod_log_channel_id": str(payload.get("mod_log_channel_id", ""))[:24],
                "welcome_channel_id": str(payload.get("welcome_channel_id", ""))[:24],
                "leave_channel_id": str(payload.get("leave_channel_id", ""))[:24],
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
                (guild_id, *defaults.values()),
            )
            conn.commit()
        row = conn.execute("SELECT * FROM guild_settings WHERE guild_id=?", (guild_id,)).fetchone()
    return jsonify({"settings": dict(row) if row else {}})


if __name__ == "__main__":
    from waitress import serve

    serve(app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))))
