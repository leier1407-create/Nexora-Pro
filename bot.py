import json
import os
import sqlite3

from flask import Flask, jsonify, render_template_string, request

DATABASE_PATH = os.getenv("DATABASE_PATH", "warnings.db")
app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False


def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_db():
    conn = get_db_connection()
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
    conn.commit()
    conn.close()


ensure_db()


def serialize_settings(row):
    if row is None:
        return {}
    return dict(row)


@app.route("/")
def index():
    return render_template_string(
        """
        <!doctype html>
        <html lang="de">
        <head>
            <meta charset="utf-8">
            <title>Nexora Dashboard</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 2rem; background: #0f172a; color: #e2e8f0; }
                .card { background: #111827; border-radius: 12px; padding: 1.2rem; margin-bottom: 1rem; }
                .muted { color: #94a3b8; }
                table { border-collapse: collapse; width: 100%; }
                th, td { padding: 0.7rem; border-bottom: 1px solid #334155; text-align: left; }
                code { background: #0b1220; padding: 0.2rem 0.5rem; border-radius: 6px; }
                button { background: #2563eb; color: white; border: none; border-radius: 8px; padding: 0.6rem 1rem; cursor: pointer; }
                input, select { width: 100%; padding: 0.6rem; border-radius: 8px; border: 1px solid #475569; background: #020817; color: white; }
            </style>
        </head>
        <body>
            <h1>Nexora Dashboard</h1>
            <div class="card">
                <div class="muted">Bot und Dashboard sind aktiv.</div>
                <p>Zur schnellen Prüfung: <code>/health</code>, <code>/api/guilds</code></p>
            </div>
            <div class="card">
                <h2>Guild-Übersicht</h2>
                <table>
                    <thead>
                        <tr>
                            <th>guild_id</th>
                            <th>links_enabled</th>
                            <th>spam_enabled</th>
                            <th>spam_limit</th>
                            <th>spam_window_seconds</th>
                        </tr>
                    </thead>
                    <tbody id="guild-rows"></tbody>
                </table>
            </div>
            <div class="card">
                <h2>Guild-Einstellungen laden</h2>
                <input id="guild-id" type="text" placeholder="Guild ID" />
                <div style="margin-top: 1rem;">
                    <button onclick="loadGuildSettings()">Laden</button>
                </div>
                <pre id="guild-settings" class="muted"></pre>
            </div>
            <script>
                async function fetchJson(url) {
                    const response = await fetch(url);
                    return await response.json();
                }

                async function loadGuilds() {
                    const data = await fetchJson('/api/guilds');
                    const rows = document.getElementById('guild-rows');
                    rows.innerHTML = '';
                    for (const guild of data.guilds || []) {
                        const tr = document.createElement('tr');
                        tr.innerHTML = `
                            <td>${guild.guild_id}</td>
                            <td>${guild.links_enabled}</td>
                            <td>${guild.spam_enabled}</td>
                            <td>${guild.spam_limit}</td>
                            <td>${guild.spam_window_seconds}</td>
                        `;
                        rows.appendChild(tr);
                    }
                }

                async function loadGuildSettings() {
                    const guildId = document.getElementById('guild-id').value;
                    const data = await fetchJson(`/api/guilds/${guildId}/settings`);
                    document.getElementById('guild-settings').textContent = JSON.stringify(data, null, 2);
                }

                loadGuilds();
            </script>
        </body>
        </html>
        """
    )


@app.route("/health")
def health_check():
    return jsonify({"ok": True, "database": DATABASE_PATH})


@app.route("/api/guilds")
def list_guild_settings():
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT * FROM guild_settings ORDER BY guild_id ASC"
    ).fetchall()
    conn.close()
    return jsonify({"guilds": [serialize_settings(row) for row in rows]})


@app.route("/api/guilds/<guild_id>/settings", methods=["GET", "POST"])
def guild_settings(guild_id):
    conn = get_db_connection()
    if request.method == "POST":
        payload = request.get_json(silent=True) or {}
        defaults = {
            "mod_log_channel_id": payload.get("mod_log_channel_id", ""),
            "welcome_channel_id": payload.get("welcome_channel_id", ""),
            "leave_channel_id": payload.get("leave_channel_id", ""),
            "welcome_message": payload.get("welcome_message", "Willkommen {user} auf {server}!"),
            "leave_message": payload.get("leave_message", "{user} hat den Server verlassen."),
            "links_enabled": int(payload.get("links_enabled", 0)),
            "spam_enabled": int(payload.get("spam_enabled", 0)),
            "spam_limit": int(payload.get("spam_limit", 5)),
            "spam_window_seconds": int(payload.get("spam_window_seconds", 8)),
        }
        conn.execute(
            """
            INSERT INTO guild_settings (
                guild_id, mod_log_channel_id, welcome_channel_id, leave_channel_id,
                welcome_message, leave_message, links_enabled, spam_enabled,
                spam_limit, spam_window_seconds
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET
                mod_log_channel_id = excluded.mod_log_channel_id,
                welcome_channel_id = excluded.welcome_channel_id,
                leave_channel_id = excluded.leave_channel_id,
                welcome_message = excluded.welcome_message,
                leave_message = excluded.leave_message,
                links_enabled = excluded.links_enabled,
                spam_enabled = excluded.spam_enabled,
                spam_limit = excluded.spam_limit,
                spam_window_seconds = excluded.spam_window_seconds
            """,
            (
                str(guild_id),
                defaults["mod_log_channel_id"],
                defaults["welcome_channel_id"],
                defaults["leave_channel_id"],
                defaults["welcome_message"],
                defaults["leave_message"],
                defaults["links_enabled"],
                defaults["spam_enabled"],
                defaults["spam_limit"],
                defaults["spam_window_seconds"],
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM guild_settings WHERE guild_id=?", (str(guild_id),)).fetchone()
        conn.close()
        return jsonify({"status": "ok", "settings": serialize_settings(row)})

    row = conn.execute("SELECT * FROM guild_settings WHERE guild_id=?", (str(guild_id),)).fetchone()
    conn.close()
    return jsonify({"settings": serialize_settings(row)})


def configure_bot(bot):
    bot.dashboard_app = app
    bot.dashboard_url = "/"
    return bot


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("SERVER_PORT", "5000")))
