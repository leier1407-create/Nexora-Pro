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
bot = commands.Bot(command_prefix="!", intents=intents)
message_timestamps = defaultdict(lambda: deque(maxlen=20))
LINK_PATTERN = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)


async def initialize_database():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS warnings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, moderator_id INTEGER NOT NULL,
            reason TEXT NOT NULL, created_at TEXT NOT NULL)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS guild_settings (
            guild_id TEXT PRIMARY KEY, mod_log_channel_id TEXT NOT NULL DEFAULT '',
            welcome_channel_id TEXT NOT NULL DEFAULT '', leave_channel_id TEXT NOT NULL DEFAULT '',
            welcome_message TEXT NOT NULL DEFAULT 'Willkommen {user} auf {server}!',
            leave_message TEXT NOT NULL DEFAULT '{user} hat den Server verlassen.',
            links_enabled INTEGER NOT NULL DEFAULT 0, spam_enabled INTEGER NOT NULL DEFAULT 0,
            spam_limit INTEGER NOT NULL DEFAULT 5, spam_window_seconds INTEGER NOT NULL DEFAULT 8)""")
        await db.commit()


async def get_guild_settings(guild_id):
    defaults = {
        "mod_log_channel_id": "", "welcome_channel_id": "", "leave_channel_id": "",
        "welcome_message": "Willkommen {user} auf {server}!", "leave_message": "{user} hat den Server verlassen.",
        "links_enabled": 0, "spam_enabled": 0, "spam_limit": 5, "spam_window_seconds": 8,
    }
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM guild_settings WHERE guild_id=?", (str(guild_id),))
        row = await cursor.fetchone()
    if row:
        defaults.update(dict(row))
    return defaults


async def log_moderation(guild, title, description):
    if guild is None:
        return
    settings = await get_guild_settings(guild.id)
    try:
        channel_id = int(settings["mod_log_channel_id"] or FALLBACK_MOD_LOG_CHANNEL_ID)
    except (TypeError, ValueError):
        channel_id = 0
    channel = guild.get_channel(channel_id) if channel_id else None
    if not isinstance(channel, discord.TextChannel):
        return
    try:
        await channel.send(embed=discord.Embed(title=title, description=(description or "")[:4000], color=discord.Color.orange(), timestamp=discord.utils.utcnow()))
    except (discord.Forbidden, discord.HTTPException):
        log.exception("Moderationslog konnte nicht gesendet werden.")


async def check_target(interaction, member):
    guild, moderator = interaction.guild, interaction.user
    if guild is None or not isinstance(moderator, discord.Member):
        return "Dieser Befehl kann nur auf einem Server verwendet werden."
    if member.id in (moderator.id, guild.owner_id) or (bot.user and member.id == bot.user.id):
        return "Dieses Mitglied kann nicht als Ziel verwendet werden."
    if moderator.id != guild.owner_id and member.top_role >= moderator.top_role:
        return "Deine höchste Rolle muss über der des Ziels liegen."
    if guild.me is None or member.top_role >= guild.me.top_role:
        return "Die höchste Rolle des Bots muss über der des Ziels liegen."
    return None


async def has_bot_permission(interaction, permission_name):
    member = interaction.guild.me if interaction.guild else None
    if member is None or not getattr(member.guild_permissions, permission_name, False):
        await interaction.response.send_message(f"Dem Bot fehlt `{permission_name}`.", ephemeral=True)
        return False
    return True


@bot.event
async def setup_hook():
    await initialize_database()
    synced = await bot.tree.sync()
    log.info("%s Slash-Commands synchronisiert.", len(synced))


@bot.event
async def on_ready():
    log.info("Discord-Bot angemeldet als %s", bot.user)


@bot.event
async def on_message(message):
    if message.guild is None or message.author.bot or not isinstance(message.author, discord.Member):
        return
    settings = await get_guild_settings(message.guild.id)
    reason = "Link-Filter" if settings["links_enabled"] and LINK_PATTERN.search(message.content) else None
    if settings["spam_enabled"]:
        timestamps = message_timestamps[(message.guild.id, message.author.id)]
        now = discord.utils.utcnow().timestamp()
        while timestamps and now - timestamps[0] > int(settings["spam_window_seconds"]):
            timestamps.popleft()
        timestamps.append(now)
        if len(timestamps) >= int(settings["spam_limit"]):
            reason = reason or "Spam-Filter"
            timestamps.clear()
    if reason:
        try:
            await message.delete()
            await log_moderation(message.guild, "Auto-Moderation", f"Nachricht von {message.author.mention} in {message.channel.mention} entfernt. Regel: {reason}.")
        except discord.Forbidden:
            log.warning("Keine Berechtigung, eine Auto-Mod-Nachricht zu löschen.")
        except discord.HTTPException:
            log.exception("Auto-Mod konnte Nachricht nicht löschen.")
    await bot.process_commands(message)


def format_member_message(template, member):
    return template.replace("{user}", str(member)).replace("{server}", member.guild.name).replace("{member_count}", str(member.guild.member_count or 0))[:1900]


@bot.event
async def on_member_join(member):
    settings = await get_guild_settings(member.guild.id)
    channel = member.guild.get_channel(int(settings["welcome_channel_id"] or 0))
    if isinstance(channel, discord.TextChannel):
        await channel.send(format_member_message(settings["welcome_message"], member), allowed_mentions=discord.AllowedMentions.none())
    await log_moderation(member.guild, "Mitglied beigetreten", f"{member} (`{member.id}`) ist beigetreten.")


@bot.event
async def on_member_remove(member):
    settings = await get_guild_settings(member.guild.id)
    channel = member.guild.get_channel(int(settings["leave_channel_id"] or 0))
    if isinstance(channel, discord.TextChannel):
        await channel.send(format_member_message(settings["leave_message"], member), allowed_mentions=discord.AllowedMentions.none())
    await log_moderation(member.guild, "Mitglied ausgetreten", f"{member} (`{member.id}`) hat den Server verlassen.")


async def perform_moderation(interaction, member, permission, action, reason):
    if not await has_bot_permission(interaction, permission):
        return
    error = await check_target(interaction, member)
    if error:
        await interaction.response.send_message(error, ephemeral=True)
        return
    try:
        await action()
        await interaction.response.send_message(f"Aktion für {member.mention} ausgeführt. Grund: {reason}")
        await log_moderation(interaction.guild, "Moderation", f"Mitglied: {member.mention}\nModerator: {interaction.user.mention}\nGrund: {reason}")
    except discord.Forbidden:
        await interaction.response.send_message("Discord hat die Aktion verweigert; prüfe Berechtigungen und Rollenreihenfolge.", ephemeral=True)
    except discord.HTTPException:
        log.exception("Moderationsaktion fehlgeschlagen.")
        await interaction.response.send_message("Die Aktion ist fehlgeschlagen.", ephemeral=True)


@bot.tree.command(name="timeout", description="Gibt einem Mitglied einen Timeout.")
@app_commands.describe(mitglied="Mitglied", minuten="Minuten, maximal 40320", grund="Grund")
async def timeout_cmd(interaction: discord.Interaction, mitglied: discord.Member, minuten: app_commands.Range[int, 1, 40320], grund: str = "Kein Grund angegeben"):
    await perform_moderation(interaction, mitglied, "moderate_members", lambda: mitglied.timeout(timedelta(minutes=minuten), reason=grund), grund)


@bot.tree.command(name="kick", description="Wirft ein Mitglied vom Server.")
async def kick_cmd(interaction: discord.Interaction, mitglied: discord.Member, grund: str = "Kein Grund angegeben"):
    await perform_moderation(interaction, mitglied, "kick_members", lambda: mitglied.kick(reason=grund), grund)


@bot.tree.command(name="ban", description="Bannt ein Mitglied vom Server.")
async def ban_cmd(interaction: discord.Interaction, mitglied: discord.Member, grund: str = "Kein Grund angegeben"):
    await perform_moderation(interaction, mitglied, "ban_members", lambda: mitglied.ban(reason=grund), grund)


@bot.tree.command(name="warn", description="Vermerkt eine Verwarnung.")
async def warn_cmd(interaction: discord.Interaction, mitglied: discord.Member, grund: str):
    if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.moderate_members:
        await interaction.response.send_message("Du benötigst Mitglieder moderieren.", ephemeral=True)
        return
    error = await check_target(interaction, mitglied)
    if error:
        await interaction.response.send_message(error, ephemeral=True)
        return
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute("INSERT INTO warnings (guild_id,user_id,moderator_id,reason,created_at) VALUES (?,?,?,?,?)", (interaction.guild_id, mitglied.id, interaction.user.id, grund, discord.utils.utcnow().isoformat()))
        await db.commit()
    await interaction.response.send_message(f"{mitglied.mention} verwarnt (ID `{cursor.lastrowid}`). Grund: {grund}")
    await log_moderation(interaction.guild, "Verwarnung", f"Mitglied: {mitglied.mention}\nModerator: {interaction.user.mention}\nGrund: {grund}")


@bot.tree.command(name="warnungen", description="Zeigt die letzten zehn Verwarnungen.")
async def warnungen(interaction: discord.Interaction, mitglied: discord.Member):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute("SELECT id,moderator_id,reason,created_at FROM warnings WHERE guild_id=? AND user_id=? ORDER BY id DESC LIMIT 10", (interaction.guild_id, mitglied.id))
        rows = await cursor.fetchall()
    if not rows:
        await interaction.response.send_message("Keine Verwarnungen gefunden.", ephemeral=True)
        return
    await interaction.response.send_message("\n".join(f"`#{r[0]}` — {r[2]} (Moderator <@{r[1]}>, {r[3][:10]})" for r in rows), ephemeral=True)


@bot.tree.command(name="warnung_loeschen", description="Löscht eine Verwarnung anhand ihrer ID.")
async def warnung_loeschen(interaction: discord.Interaction, warnungs_id: int):
    if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.moderate_members:
        await interaction.response.send_message("Du benötigst Mitglieder moderieren.", ephemeral=True)
        return
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute("DELETE FROM warnings WHERE id=? AND guild_id=?", (warnungs_id, interaction.guild_id))
        await db.commit()
    if not cursor.rowcount:
        await interaction.response.send_message("Verwarnungs-ID nicht gefunden.", ephemeral=True)
        return
    await interaction.response.send_message(f"Verwarnung `{warnungs_id}` gelöscht.")


def run_dashboard():
    port = int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000")))
    log.info("Dashboard lauscht auf 0.0.0.0:%s", port)
    serve(dashboard_app, host="0.0.0.0", port=port, threads=4)


if __name__ == "__main__":
    Thread(target=run_dashboard, name="nexora-dashboard", daemon=True).start()
    bot.run(TOKEN)
