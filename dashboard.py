import logging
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
            if permissions & 0x8 or permissions & 0x20:  # Administrator / Manage Server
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
    return render_template_string(DASHBOARD_HTML, logged_in=bool(session.get("discord_id")), username=session.get("username", ""))


@app.route("/health")
def health_check():
    return jsonify({"ok": True})


@app.route("/api/auth-status")
def auth_status():
    """Safe diagnostic endpoint: reports session state, never secrets or tokens."""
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
        app.logger.warning("Discord OAuth returned an error: %s", request.args.get("error"))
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
    # Flask-Session stores this server-side, avoiding oversized browser cookies.
    session["guilds"] = guild_response.json()
    app.logger.info("OAuth login succeeded for Discord user %s", user["id"])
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
    saved = {}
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


DASHBOARD_HTML = """<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nexora Dashboard</title><style>
:root{color-scheme:dark}body{font-family:system-ui,Arial,sans-serif;margin:0;background:#0f172a;color:#e2e8f0}
main{max-width:950px;margin:2rem auto;padding:0 1rem}.card{background:#111c31;border:1px solid #26354d;border-radius:14px;padding:1.2rem;margin:1rem 0}
.row{display:flex;gap:.8rem;align-items:center;flex-wrap:wrap}label{display:block;margin:.8rem 0 .3rem}input,select,textarea,button{font:inherit;padding:.65rem;border-radius:8px;border:1px solid #475569;background:#0b1220;color:#e2e8f0}
input,select,textarea{width:100%;box-sizing:border-box}textarea{min-height:75px}button,.button{cursor:pointer;background:#2563eb;color:white;text-decoration:none;border:0;padding:.7rem 1rem;border-radius:8px}
.muted{color:#a7b3c5}.ok{color:#86efac}.bad{color:#fca5a5}pre{white-space:pre-wrap;overflow-wrap:anywhere}#settings{display:none}
</style></head><body><main><h1>Nexora Dashboard</h1>
<div class="card"><h2>Login- und Sessionstatus</h2><p id="status">Status wird geprüft …</p><pre id="diagnostics" class="muted"></pre>
{% if logged_in %}<p>Angemeldet als <strong>{{ username }}</strong>. <a class="button" href="{{ url_for('logout') }}">Abmelden</a></p>
{% else %}<p>Noch nicht angemeldet.</p><a class="button" href="{{ url_for('login') }}">Mit Discord anmelden</a>{% endif %}
<div id="login-error" class="bad"></div></div>
<div id="guild-card" class="card" {% if not logged_in %}hidden{% endif %}><h2>Server-Einstellungen</h2>
<p class="muted">Wähle einen Server, auf dem du Administrator- oder „Server verwalten“-Berechtigung hast.</p>
<label for="guild">Server</label><select id="guild"><option value="">Server werden geladen …</option></select><p id="guild-message" class="muted"></p>
<form id="settings"><label>Moderationslog-Kanal-ID</label><input name="mod_log_channel_id">
<label>Willkommenskanal-ID</label><input name="welcome_channel_id"><label>Abschiedskanal-ID</label><input name="leave_channel_id">
<label>Willkommensnachricht</label><textarea name="welcome_message"></textarea><label>Abschiedsnachricht</label><textarea name="leave_message"></textarea>
<label>Link-Filter (0 aus, 1 an)</label><select name="links_enabled"><option value="0">Aus</option><option value="1">An</option></select>
<label>Spam-Filter (0 aus, 1 an)</label><select name="spam_enabled"><option value="0">Aus</option><option value="1">An</option></select>
<label>Spam-Limit (2–20)</label><input name="spam_limit" type="number" min="2" max="20"><label>Spam-Zeitfenster in Sekunden (1–120)</label><input name="spam_window_seconds" type="number" min="1" max="120">
<p><button type="submit">Einstellungen speichern</button></p></form></div></main>
<script>
const loginError=new URLSearchParams(location.search).get('login_error');
if(loginError){document.getElementById('login-error').textContent='Anmeldung fehlgeschlagen (Diagnosecode: '+loginError+'). Bitte /api/auth-status prüfen und Host-Logs ansehen.'}
if(new URLSearchParams(location.search).has('login_success')) history.replaceState({},'',location.pathname);
async function getJson(url,options){const response=await fetch(url,options);let data={};try{data=await response.json()}catch{}if(!response.ok)throw new Error(data.error||data.message||('HTTP '+response.status));return data}
async function showStatus(){const el=document.getElementById('status'),diag=document.getElementById('diagnostics');try{const d=await getJson('/api/auth-status');el.textContent=d.authenticated?'Discord-Login aktiv — Sitzung wird erkannt.':'Keine aktive Dashboard-Sitzung — der Browser wird zum Login weitergeleitet.';el.className=d.authenticated?'ok':'bad';diag.textContent=JSON.stringify(d,null,2)}catch(e){el.textContent='Status konnte nicht geladen werden: '+e.message;el.className='bad'}}
async function loadGuilds(){const select=document.getElementById('guild'),msg=document.getElementById('guild-message');try{const data=await getJson('/api/guilds');select.innerHTML='<option value="">Server auswählen …</option>';for(const g of data.guilds){const o=document.createElement('option');o.value=g.id;o.textContent=g.name+(g.configured?' (konfiguriert)':'');select.appendChild(o)}if(!data.guilds.length)msg.textContent='Keine Server mit den erforderlichen Berechtigungen gefunden.'}catch(e){msg.textContent='Server konnten nicht geladen werden: '+e.message}}
async function loadSettings(){const id=document.getElementById('guild').value,form=document.getElementById('settings'),msg=document.getElementById('guild-message');form.style.display='none';if(!id)return;try{const d=await getJson('/api/guilds/'+encodeURIComponent(id)+'/settings');const s=d.settings||{};for(const el of form.elements)if(el.name)el.value=s[el.name]??({welcome_message:'Willkommen {user} auf {server}!',leave_message:'{user} hat den Server verlassen.',spam_limit:5,spam_window_seconds:8}[el.name]??'');form.style.display='block';msg.textContent=Object.keys(s).length?'Gespeicherte Einstellungen geladen.':'Für diesen Server gibt es noch Einstellungen; Standardwerte werden angezeigt.'}catch(e){msg.textContent='Einstellungen konnten nicht geladen werden: '+e.message}}
document.getElementById('guild').addEventListener('change',loadSettings);
document.getElementById('settings').addEventListener('submit',async e=>{e.preventDefault();const id=document.getElementById('guild').value;if(!id)return;const payload=Object.fromEntries(new FormData(e.target).entries());for(const k of ['links_enabled','spam_enabled','spam_limit','spam_window_seconds'])payload[k]=Number(payload[k]);try{await getJson('/api/guilds/'+encodeURIComponent(id)+'/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});document.getElementById('guild-message').textContent='Einstellungen gespeichert.'}catch(err){document.getElementById('guild-message').textContent='Speichern fehlgeschlagen: '+err.message}});
showStatus();{% if logged_in %}loadGuilds();{% endif %}
</script></body></html>"""


if __name__ == "__main__":
    from waitress import serve

    serve(app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))))
