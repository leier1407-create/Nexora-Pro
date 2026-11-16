import json
import logging
import os
import re
from collections import defaultdict, deque
from datetime import timedelta
from threading import Thread

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
from waitress import serve

from dashboard import app as dashboard_app

load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("nexora")
TOKEN = os.getenv("DISCORD_TOKEN")
DATABASE_PATH = os.getenv("DATABASE_PATH", "warnings.db")
FALLBACK_MOD_LOG_CHANNEL_ID = int(os.getenv("MOD_LOG_CHANNEL_ID", "0"))
if not TOKEN:
    raise RuntimeError("Die Umgebungsvariable DISCORD_TOKEN fehlt.")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.voice_states = True
bot = commands.Bot(command_prefix="!", intents=intents)
messages = defaultdict(lambda: deque(maxlen=50))
joins = defaultdict(lambda: deque(maxlen=100))
LINK_PATTERN = re.compile(r"(?:https?://|www\.)\S+", re.I)
DEFAULTS = {
    "mod_log_channel_id": "", "welcome_channel_id": "", "leave_channel_id": "",
    "welcome_message": "Willkommen {user} auf {server}!", "leave_message": "{user} hat den Server verlassen.",
    "links_enabled": 0, "spam_enabled": 0, "spam_limit": 5, "spam_window_seconds": 8,
    "raid_enabled": 0, "raid_join_count": 8, "raid_window_seconds": 30,
    "honeypot_channel_id": "", "autorole_id": "", "captcha_enabled": 0,
    "captcha_channel_id": "", "reaction_roles": "", "afk_channel_id": "",
    "voice_xp_enabled": 0, "voice_xp_per_minute": 1, "voice_role_id": "",
    "suggestion_channel_id": "", "application_channel_id": "", "giveaway_channel_id": "",
    "feedback_channel_id": "", "stats_channel_id": "", "ticket_category_id": "",
    "support_ping_role_id": "", "support_hours": "", "team_roles": "",
    "backup_channel_id": "", "backup_interval_hours": 24, "backup_enabled": 0,
    "team_history_channel_id": "", "team_role_changes_enabled": 0,
}

async def initialize_database():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS warnings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, moderator_id INTEGER NOT NULL,
            reason TEXT NOT NULL, created_at TEXT NOT NULL)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS guild_config (
            guild_id TEXT PRIMARY KEY, config_json TEXT NOT NULL DEFAULT '{}')""")
        await db.execute("""CREATE TABLE IF NOT EXISTS voice_xp (
            guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL, xp INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(guild_id,user_id))""")
        await db.commit()

async def get_settings(guild_id):
    result = DEFAULTS.copy()
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("SELECT config_json FROM guild_config WHERE guild_id=?", (str(guild_id),))
        row = await cur.fetchone()
    if row:
        try:
            result.update(json.loads(row[0]))
        except (TypeError, ValueError):
            log.exception("Ungültige Serverkonfiguration für %s", guild_id)
    return result

async def log_event(guild, title, description):
    if guild is None:
        return
    settings = await get_settings(guild.id)
    try:
        cid = int(settings.get("mod_log_channel_id") or FALLBACK_MOD_LOG_CHANNEL_ID)
    except (ValueError, TypeError):
        return
    channel = guild.get_channel(cid) if cid else None
    if isinstance(channel, discord.TextChannel):
        try:
            await channel.send(embed=discord.Embed(title=title, description=description[:4000],
                color=discord.Color.orange(), timestamp=discord.utils.utcnow()))
        except discord.HTTPException:
            log.exception("Log konnte nicht gesendet werden")

def format_template(template, member):
    return str(template).replace("{user}", str(member)).replace("{server}", member.guild.name).replace(
        "{member_count}", str(member.guild.member_count or 0))[:1900]

async def valid_target(interaction, member):
    guild, moderator = interaction.guild, interaction.user
    if guild is None or not isinstance(moderator, discord.Member):
        return "Nur auf einem Server verfügbar."
    if member.id in (moderator.id, guild.owner_id) or (bot.user and member.id == bot.user.id):
        return "Dieses Mitglied kann nicht als Ziel verwendet werden."
    if moderator.id != guild.owner_id and member.top_role >= moderator.top_role:
        return "Deine höchste Rolle muss über der des Ziels liegen."
    if guild.me is None or member.top_role >= guild.me.top_role:
        return "Die Bot-Rolle muss über der des Ziels liegen."
    return None

async def moderate(interaction, member, permission, action, reason):
    if not getattr(interaction.user.guild_permissions, permission, False):
        return await interaction.response.send_message("Dir fehlt die nötige Berechtigung.", ephemeral=True)
    problem = await valid_target(interaction, member)
    if problem:
        return await interaction.response.send_message(problem, ephemeral=True)
    try:
        await action()
        await interaction.response.send_message(f"Aktion für {member.mention} ausgeführt: {reason}")
        await log_event(interaction.guild, "Moderation", f"Mitglied: {member.mention}\nModerator: {interaction.user.mention}\nGrund: {reason}")
    except (discord.Forbidden, discord.HTTPException):
        log.exception("Moderationsaktion fehlgeschlagen")
        if not interaction.response.is_done():
            await interaction.response.send_message("Aktion fehlgeschlagen; Rollen und Berechtigungen prüfen.", ephemeral=True)

@bot.event
async def setup_hook():
    await initialize_database()
    log.info("%d Slash-Befehle synchronisiert", len(await bot.tree.sync()))

@bot.event
async def on_ready():
    log.info("Angemeldet als %s", bot.user)

@bot.event
async def on_message(message):
    if not message.guild or message.author.bot or not isinstance(message.author, discord.Member):
        return
    s = await get_settings(message.guild.id)
    if s.get("honeypot_channel_id") and str(message.channel.id) == str(s["honeypot_channel_id"]):
        try:
            await message.delete()
            await log_event(message.guild, "Honeypot", f"Nachricht von {message.author.mention} entfernt.")
        except discord.HTTPException:
            log.exception("Honeypot cleanup failed")
        return
    reason = "Link-Filter" if int(s.get("links_enabled", 0)) and LINK_PATTERN.search(message.content) else None
    if int(s.get("spam_enabled", 0)):
        q = messages[(message.guild.id, message.author.id)]
        now = discord.utils.utcnow().timestamp()
        while q and now - q[0] > int(s.get("spam_window_seconds", 8)):
            q.popleft()
        q.append(now)
        if len(q) >= int(s.get("spam_limit", 5)):
            reason = reason or "Spam-Filter"
            q.clear()
    if reason:
        try:
            await message.delete()
            await log_event(message.guild, "Auto-Moderation", f"{message.author.mention} in {message.channel.mention}: {reason}")
        except discord.HTTPException:
            log.exception("Auto-mod failed")
    await bot.process_commands(message)

@bot.event
async def on_member_join(member):
    s = await get_settings(member.guild.id)
    rid = str(s.get("autorole_id", ""))
    if rid.isdecimal():
        role = member.guild.get_role(int(rid))
        if role:
            try:
                await member.add_roles(role, reason="Configured autorole")
            except discord.HTTPException:
                log.exception("Autorole failed")
    cid = int(s.get("welcome_channel_id") or 0)
    channel = member.guild.get_channel(cid) if cid else None
    if isinstance(channel, discord.TextChannel):
        await channel.send(format_template(s["welcome_message"], member), allowed_mentions=discord.AllowedMentions.none())
    await log_event(member.guild, "Beitritt", f"{member} (`{member.id}`) ist beigetreten.")
    if int(s.get("raid_enabled", 0)):
        q = joins[member.guild.id]
        now = discord.utils.utcnow().timestamp()
        while q and now - q[0] > int(s.get("raid_window_seconds", 30)):
            q.popleft()
        q.append(now)
        if len(q) >= int(s.get("raid_join_count", 8)):
            await log_event(member.guild, "Raidverdacht", f"{len(q)} Beitritte innerhalb des Zeitfensters erkannt.")

@bot.event
async def on_member_remove(member):
    s = await get_settings(member.guild.id)
    cid = int(s.get("leave_channel_id") or 0)
    channel = member.guild.get_channel(cid) if cid else None
    if isinstance(channel, discord.TextChannel):
        await channel.send(format_template(s["leave_message"], member), allowed_mentions=discord.AllowedMentions.none())
    await log_event(member.guild, "Austritt", f"{member} (`{member.id}`) hat den Server verlassen.")

@bot.event
async def on_member_update(before, after):
    if before.roles == after.roles:
        return
    s = await get_settings(after.guild.id)
    if int(s.get("team_role_changes_enabled", 0)):
        added = [r.name for r in after.roles if r not in before.roles]
        removed = [r.name for r in before.roles if r not in after.roles]
        await log_event(after.guild, "Rollenänderung", f"{after.mention}\nHinzugefügt: {', '.join(added) or '—'}\nEntfernt: {', '.join(removed) or '—'}")

@bot.event
async def on_voice_state_update(member, before, after):
    s = await get_settings(member.guild.id)
    rid = str(s.get("voice_role_id", ""))
    role = member.guild.get_role(int(rid)) if rid.isdecimal() else None
    if role and bool(before.channel) != bool(after.channel):
        try:
            if after.channel:
                await member.add_roles(role, reason="Voice role")
            else:
                await member.remove_roles(role, reason="Left voice")
        except discord.HTTPException:
            log.exception("Voice role update failed")
    if int(s.get("voice_xp_enabled", 0)) and before.channel and after.channel and before.channel == after.channel:
        async with aiosqlite.connect(DATABASE_PATH) as db:
            await db.execute("INSERT INTO voice_xp(guild_id,user_id,xp) VALUES(?,?,?) ON CONFLICT(guild_id,user_id) DO UPDATE SET xp=xp+excluded.xp",
                (member.guild.id, member.id, int(s.get("voice_xp_per_minute", 1))))
            await db.commit()

@bot.tree.command(name="timeout", description="Gibt einem Mitglied einen Timeout.")
@app_commands.describe(mitglied="Mitglied", minuten="Minuten", grund="Grund")
async def timeout_cmd(interaction: discord.Interaction, mitglied: discord.Member, minuten: app_commands.Range[int, 1, 40320], grund: str = "Kein Grund angegeben"):
    await moderate(interaction, mitglied, "moderate_members", lambda: mitglied.timeout(timedelta(minutes=minuten), reason=grund), grund)

@bot.tree.command(name="kick", description="Wirft ein Mitglied vom Server.")
async def kick_cmd(interaction: discord.Interaction, mitglied: discord.Member, grund: str = "Kein Grund angegeben"):
    await moderate(interaction, mitglied, "kick_members", lambda: mitglied.kick(reason=grund), grund)

@bot.tree.command(name="ban", description="Bannt ein Mitglied vom Server.")
async def ban_cmd(interaction: discord.Interaction, mitglied: discord.Member, grund: str = "Kein Grund angegeben"):
    await moderate(interaction, mitglied, "ban_members", lambda: mitglied.ban(reason=grund), grund)

@bot.tree.command(name="warn", description="Vermerkt eine Verwarnung.")
async def warn_cmd(interaction: discord.Interaction, mitglied: discord.Member, grund: str):
    if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.moderate_members:
        return await interaction.response.send_message("Dir fehlt Mitglieder moderieren.", ephemeral=True)
    problem = await valid_target(interaction, mitglied)
    if problem:
        return await interaction.response.send_message(problem, ephemeral=True)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("INSERT INTO warnings(guild_id,user_id,moderator_id,reason,created_at) VALUES(?,?,?,?,?)",
            (interaction.guild_id, mitglied.id, interaction.user.id, grund, discord.utils.utcnow().isoformat()))
        await db.commit()
    await interaction.response.send_message(f"{mitglied.mention} verwarnt (ID `{cur.lastrowid}`). Grund: {grund}")
    await log_event(interaction.guild, "Verwarnung", f"Mitglied: {mitglied.mention}\nModerator: {interaction.user.mention}\nGrund: {grund}")

@bot.tree.command(name="warnungen", description="Zeigt Verwarnungen eines Mitglieds.")
async def warnungen(interaction: discord.Interaction, mitglied: discord.Member):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("SELECT id,moderator_id,reason,created_at FROM warnings WHERE guild_id=? AND user_id=? ORDER BY id DESC LIMIT 10", (interaction.guild_id, mitglied.id))
        rows = await cur.fetchall()
    text = "\n".join(f"#{r[0]} — {r[2]} (Moderator <@{r[1]}>, {r[3][:10]})" for r in rows) or "Keine Verwarnungen gefunden."
    await interaction.response.send_message(text[:1900], ephemeral=True)

@bot.tree.command(name="warnung_loeschen", description="Löscht eine Verwarnung anhand ihrer ID.")
async def warnung_loeschen(interaction: discord.Interaction, warnungs_id: int):
    if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.moderate_members:
        return await interaction.response.send_message("Dir fehlt Mitglieder moderieren.", ephemeral=True)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("DELETE FROM warnings WHERE id=? AND guild_id=?", (warnungs_id, interaction.guild_id))
        await db.commit()
    await interaction.response.send_message("Verwarnung gelöscht." if cur.rowcount else "Verwarnungs-ID nicht gefunden.", ephemeral=True)


def run_dashboard():
    serve(dashboard_app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))), threads=4)

if __name__ == "__main__":
    Thread(target=run_dashboard, name="nexora-dashboard", daemon=True).start()
    bot.run(TOKEN)
