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
    """Fetch only selectable message channels using the bot token; never expose the token."""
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
    # Discord channel type 0 = text, 5 = announcement/news.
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
    channels = fetch_text_channels(guild_id)
    return jsonify({
        "channels": [
            {"id": str(channel["id"]), "name": channel.get("name", "textkanal"), "type": channel["type"]}
            for channel in channels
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
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nexora Dashboard</title><style>
:root{color-scheme:dark}*{box-sizing:border-box}body{font-family:system-ui,Arial,sans-serif;margin:0;background:#08141f;color:#e2e8f0}
main{max-width:1100px;margin:0 auto;padding:2rem 1rem 3rem}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:1rem}
.card{background:#0f1c2d;border:1px solid #24364d;border-radius:16px;padding:1.1rem;margin:1rem 0}.row{display:flex;gap:.75rem;align-items:center;flex-wrap:wrap}
.muted{color:#9ab0c7}.ok{color:#8be9b8}.warn{color:#fbbf24}.bad{color:#fca5a5}a.button,button{display:inline-block;border:0;border-radius:10px;padding:.7rem 1rem;cursor:pointer;background:#2563eb;color:#fff;text-decoration:none;font-weight:600}
a.button.secondary{background:#1f2937}label{display:block;margin:.9rem 0 .35rem;font-weight:600}
input,select,textarea{width:100%;padding:.7rem .8rem;border-radius:10px;border:1px solid #38506a;background:#091521;color:#edf6ff;font:inherit}textarea{min-height:90px;resize:vertical}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#0002;border-radius:12px;padding:1rem}#guild-settings{display:none}
</style></head><body><main><h1>Nexora Dashboard</h1>
<div class="card"><h2>Login-Status</h2><div id="status" class="muted">Status wird geprüft…</div><div id="login-message" class="muted"></div><pre id="diagnostics" class="muted"></pre>
{% if logged_in %}<div class="row"><strong>Angemeldet als {{ username }}</strong><a class="button secondary" href="{{ url_for('logout') }}">Abmelden</a></div>
{% else %}<a class="button" href="{{ url_for('login') }}">Mit Discord anmelden</a>{% endif %}</div>
<div class="grid"><div class="card"><h2>System</h2><ul><li>OAuth: <span id="oauth-status">…</span></li><li>Session: <span id="session-status">…</span></li><li>Server-API: <span id="guild-api-status">…</span></li></ul></div>
<div class="card"><h2>Moderation</h2><p class="muted">Timeout, Kick, Ban, Warnungen und Auto-Moderation.</p></div></div>
<div class="card" {% if not logged_in %}hidden{% endif %}><h2>Server-Einstellungen</h2><label for="guild">Server auswählen</label><select id="guild"><option value="">Server werden geladen…</option></select>
<p id="guild-message" class="muted">Wähle einen Server, den du verwalten darfst.</p>
<form id="guild-settings">
<label for="mod_log_channel_id">Moderationslog-Kanal</label><select id="mod_log_channel_id" name="mod_log_channel_id"><option value="">Nicht festgelegt</option></select>
<label for="welcome_channel_id">Willkommenskanal</label><select id="welcome_channel_id" name="welcome_channel_id"><option value="">Nicht festgelegt</option></select>
<label for="leave_channel_id">Abschiedskanal</label><select id="leave_channel_id" name="leave_channel_id"><option value="">Nicht festgelegt</option></select>
<label for="welcome_message">Willkommensnachricht</label><textarea id="welcome_message" name="welcome_message"></textarea>
<label for="leave_message">Abschiedsnachricht</label><textarea id="leave_message" name="leave_message"></textarea>
<label for="links_enabled">Link-Filter</label><select id="links_enabled" name="links_enabled"><option value="0">Aus</option><option value="1">An</option></select>
<label for="spam_enabled">Spam-Filter</label><select id="spam_enabled" name="spam_enabled"><option value="0">Aus</option><option value="1">An</option></select>
<label for="spam_limit">Spam-Limit (2–20)</label><input id="spam_limit" name="spam_limit" type="number" min="2" max="20">
<label for="spam_window_seconds">Spam-Zeitfenster in Sekunden (1–120)</label><input id="spam_window_seconds" name="spam_window_seconds" type="number" min="1" max="120">
<p><button type="submit">Einstellungen speichern</button></p></form></div></main>
<script>
const loginError=new URLSearchParams(location.search).get('login_error'),loginSuccess=new URLSearchParams(location.search).get('login_success');
if(loginError){document.getElementById('login-message').textContent='Discord-Anmeldung fehlgeschlagen. Bitte Host- und Redirect-URI prüfen.';document.getElementById('login-message').className='bad'}
if(loginSuccess){document.getElementById('login-message').textContent='Erfolgreich mit Discord angemeldet.';document.getElementById('login-message').className='ok';history.replaceState({},'',location.pathname)}
async function fetchJson(url,options={}){const res=await fetch(url,options);let data={};try{data=await res.json()}catch{}if(!res.ok)throw new Error(data.error||data.message||`HTTP ${res.status}`);return data}
async function loadAuth(){try{const d=await fetchJson('/api/auth-status');const e=document.getElementById('status');e.textContent=d.authenticated?'Authentifiziert':'Nicht angemeldet';e.className=d.authenticated?'ok':'warn';document.getElementById('diagnostics').textContent=JSON.stringify(d,null,2);document.getElementById('oauth-status').textContent=d.oauth_client_configured?'Ja':'Nein';document.getElementById('session-status').textContent=d.authenticated?'Aktiv':'Abgelaufen';document.getElementById('guild-api-status').textContent=d.authenticated?'Verfügbar':'Gesperrt'}catch(e){document.getElementById('status').textContent='Status konnte nicht geladen werden: '+e.message}}
async function loadGuilds(){try{const d=await fetchJson('/api/guilds'),s=document.getElementById('guild');s.innerHTML='<option value="">Server auswählen…</option>';for(const g of d.guilds||[]){const o=document.createElement('option');o.value=g.id;o.textContent=g.name+(g.configured?' • konfiguriert':'');s.appendChild(o)}if(!d.guilds?.length)document.getElementById('guild-message').textContent='Keine verwaltbaren Server gefunden.'}catch(e){document.getElementById('guild-message').textContent='Server konnten nicht geladen werden: '+e.message}}
async function loadSettings(){const id=document.getElementById('guild').value,form=document.getElementById('guild-settings'),msg=document.getElementById('guild-message');form.style.display='none';if(!id)return;msg.textContent='Kanäle und Einstellungen werden geladen…';try{const [channelData,settingsData]=await Promise.all([fetchJson(`/api/guilds/${encodeURIComponent(id)}/channels`),fetchJson(`/api/guilds/${encodeURIComponent(id)}/settings`)]);const settings=settingsData.settings||{};for(const key of ['mod_log_channel_id','welcome_channel_id','leave_channel_id']){const select=document.getElementById(key);select.innerHTML='<option value="">Nicht festgelegt</option>';for(const channel of channelData.channels){const o=document.createElement('option');o.value=channel.id;o.textContent='# '+channel.name;select.appendChild(o)}if(settings[key]&&!channelData.channels.some(c=>c.id===settings[key])){const o=document.createElement('option');o.value=settings[key];o.textContent='Gespeicherter Kanal (nicht mehr verfügbar)';select.appendChild(o)}select.value=settings[key]||''}
for(const field of form.elements){if(!field.name||['mod_log_channel_id','welcome_channel_id','leave_channel_id'].includes(field.name))continue;field.value=settings[field.name]??({welcome_message:'Willkommen {user} auf {server}!',leave_message:'{user} hat den Server verlassen.',spam_limit:5,spam_window_seconds:8}[field.name]??'')}
form.style.display='block';msg.textContent='Einstellungen geladen. Kanäle kannst du über die Auswahlfelder festlegen.'}catch(e){msg.textContent='Kanäle/Einstellungen konnten nicht geladen werden: '+e.message}}
document.getElementById('guild').addEventListener('change',loadSettings);
document.getElementById('guild-settings').addEventListener('submit',async e=>{e.preventDefault();const id=document.getElementById('guild').value,payload=Object.fromEntries(new FormData(e.target).entries());for(const k of ['links_enabled','spam_enabled','spam_limit','spam_window_seconds'])payload[k]=Number(payload[k]);try{await fetchJson(`/api/guilds/${encodeURIComponent(id)}/settings`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});document.getElementById('guild-message').textContent='Einstellungen gespeichert.'}catch(err){document.getElementById('guild-message').textContent='Speichern fehlgeschlagen: '+err.message}});
loadAuth();{% if logged_in %}loadGuilds();{% endif %}
</script></body></html>"""


if __name__ == "__main__":
    from waitress import serve

    serve(app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))))
