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
recent_realtime_bans: set[tuple[int, int]] = set()

LINK_PATTERN = re.compile(r"(?:https?://|www\.)\S+", re.I)

DEFAULTS = {
    "mod_log_channel_id": "",
    "welcome_channel_id": "",
    "leave_channel_id": "",
    "welcome_message": "Willkommen {user} auf {server}!",
    "leave_message": "{user} hat den Server verlassen.",
    "links_enabled": 0,
    "links_realtime_ban": 1,
    "spam_enabled": 0,
    "spam_limit": 5,
    "spam_window_seconds": 8,
    "spam_realtime_ban": 1,
    "raid_enabled": 0,
    "raid_join_count": 8,
    "raid_window_seconds": 30,
    "raid_realtime_ban": 1,
    "honeypot_channel_id": "",
    "honeypot_realtime_ban": 1,
    "autorole_id": "",
    "captcha_enabled": 0,
    "captcha_channel_id": "",
    "reaction_roles": "",
    "afk_channel_id": "",
    "voice_xp_enabled": 0,
    "voice_xp_per_minute": 1,
    "voice_role_id": "",
    "suggestion_channel_id": "",
    "application_channel_id": "",
    "giveaway_channel_id": "",
    "feedback_channel_id": "",
    "stats_channel_id": "",
    "ticket_category_id": "",
    "support_ping_role_id": "",
    "support_hours": "",
    "team_roles": "",
    "backup_channel_id": "",
    "backup_interval_hours": 24,
    "backup_enabled": 0,
    "team_history_channel_id": "",
    "team_role_changes_enabled": 0,
}


def as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return int(value) != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on", "ja"}
    return False


async def initialize_database():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            """CREATE TABLE IF NOT EXISTS warnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                moderator_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS guild_config (
                guild_id TEXT PRIMARY KEY,
                config_json TEXT NOT NULL DEFAULT '{}'
            )"""
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS voice_xp (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                xp INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(guild_id, user_id)
            )"""
        )
        await db.commit()


async def get_settings(guild_id) -> dict:
    result = DEFAULTS.copy()
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute(
            "SELECT config_json FROM guild_config WHERE guild_id=?",
            (str(guild_id),),
        )
        row = await cur.fetchone()
    if row:
        try:
            parsed = json.loads(row[0])
            if isinstance(parsed, dict):
                result.update(parsed)
        except (TypeError, ValueError):
            log.exception("Ungültige Serverkonfiguration für %s", guild_id)
    return result


async def update_settings(guild_id, updates: dict) -> dict:
    current = await get_settings(guild_id)
    current.update(updates)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            """INSERT INTO guild_config(guild_id, config_json)
               VALUES(?, ?)
               ON CONFLICT(guild_id) DO UPDATE SET config_json=excluded.config_json""",
            (str(guild_id), json.dumps(current, ensure_ascii=False)),
        )
        await db.commit()
    return current


async def log_event(guild, title, description, color=discord.Color.orange()):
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
            await channel.send(
                embed=discord.Embed(
                    title=title,
                    description=description[:4000],
                    color=color,
                    timestamp=discord.utils.utcnow(),
                )
            )
        except discord.HTTPException:
            log.exception("Log konnte nicht gesendet werden")


def format_template(template, member):
    return (
        str(template)
        .replace("{user}", str(member))
        .replace("{server}", member.guild.name)
        .replace("{member_count}", str(member.guild.member_count or 0))
    )[:1900]


def is_protected_member(member: discord.Member, guild: discord.Guild, settings: dict) -> bool:
    if member.bot or member.id == guild.owner_id:
        return True
    if bot.user and member.id == bot.user.id:
        return True

    perms = member.guild_permissions
    if perms.administrator or perms.ban_members or perms.kick_members or perms.manage_messages:
        return True

    team_role_ids = {
        int(x.strip())
        for x in str(settings.get("team_roles", "")).split(",")
        if x.strip().isdigit()
    }
    if any(role.id in team_role_ids for role in member.roles):
        return True

    return False


def can_ban_member(guild: discord.Guild, target: discord.Member, settings: dict) -> bool:
    if is_protected_member(target, guild, settings):
        return False
    me = guild.me
    if me is None or not me.guild_permissions.ban_members:
        return False
    return me.top_role > target.top_role


async def realtime_ban(
    member: discord.Member,
    reason: str,
    source_message: discord.Message | None = None,
    delete_message_seconds: int = 3600,
) -> bool:
    guild = member.guild
    settings = await get_settings(guild.id)

    if not can_ban_member(guild, member, settings):
        return False

    key = (guild.id, member.id)
    if key in recent_realtime_bans:
        return False

    recent_realtime_bans.add(key)
    try:
        if source_message is not None:
            try:
                await source_message.delete()
            except discord.HTTPException:
                pass

        try:
            await member.send(
                f"Du wurdest in Echtzeit von **{guild.name}** gebannt.\n**Grund:** {reason}"
            )
        except discord.Forbidden:
            pass

        await member.ban(
            reason=f"[Echtzeit-Ban] {reason}"[:512],
            delete_message_seconds=delete_message_seconds,
        )

        snippet = ""
        if source_message and source_message.content:
            snippet = f"\nNachricht: `{source_message.content[:500]}`"

        await log_event(
            guild,
            "Echtzeit-Ban",
            f"Mitglied: {member.mention} (`{member.id}`)\nGrund: {reason}{snippet}",
            color=discord.Color.red(),
        )
        return True
    except (discord.Forbidden, discord.HTTPException):
        log.exception("Echtzeit-Ban für %s fehlgeschlagen", member.id)
        return False
    finally:
        bot.loop.call_later(5.0, recent_realtime_bans.discard, key)


async def evaluate_message_realtime(message: discord.Message):
    if not message.guild or message.author.bot or not isinstance(message.author, discord.Member):
        return

    guild = message.guild
    member = message.author
    s = await get_settings(guild.id)

    if is_protected_member(member, guild, s):
        return

    # 1. Honeypot-Kanal -> sofortiger Echtzeit-Ban
    honeypot_id = str(s.get("honeypot_channel_id", "")).strip()
    if honeypot_id and str(message.channel.id) == honeypot_id:
        try:
            await message.delete()
        except discord.HTTPException:
            log.exception("Honeypot cleanup failed")

        if as_bool(s.get("honeypot_realtime_ban", 1)):
            banned = await realtime_ban(
                member,
                reason="Honeypot-Kanal ausgelöst",
                source_message=message,
                delete_message_seconds=86400,
            )
            if banned:
                return

        await log_event(
            guild,
            "Honeypot",
            f"Nachricht von {member.mention} in <#{message.channel.id}> entfernt.",
        )
        return

    # 2. Link-Filter
    violation_reason = None
    should_ban = False

    if as_bool(s.get("links_enabled", 0)) and LINK_PATTERN.search(message.content or ""):
        violation_reason = "Link-Filter"
        should_ban = as_bool(s.get("links_realtime_ban", 1))

    # 3. Spam-Filter
    if as_bool(s.get("spam_enabled", 0)):
        q = messages[(guild.id, member.id)]
        now = discord.utils.utcnow().timestamp()
        window = max(1, int(s.get("spam_window_seconds", 8)))
        limit = max(2, int(s.get("spam_limit", 5)))
        while q and now - q[0] > window:
            q.popleft()
        q.append(now)
        if len(q) >= limit:
            q.clear()
            violation_reason = violation_reason or f"Spam-Filter ({limit} Nachr. / {window}s)"
            should_ban = should_ban or as_bool(s.get("spam_realtime_ban", 1))

    if violation_reason:
        if should_ban:
            banned = await realtime_ban(
                member,
                reason=violation_reason,
                source_message=message,
                delete_message_seconds=3600,
            )
            if banned:
                return

        try:
            await message.delete()
            await log_event(
                guild,
                "Auto-Moderation",
                f"{member.mention} in {message.channel.mention}: {violation_reason}",
            )
        except discord.HTTPException:
            log.exception("Auto-mod failed")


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
        return await interaction.response.send_message(
            "Dir fehlt die nötige Berechtigung.", ephemeral=True
        )
    problem = await valid_target(interaction, member)
    if problem:
        return await interaction.response.send_message(problem, ephemeral=True)
    try:
        await action()
        await interaction.response.send_message(
            f"Aktion für {member.mention} ausgeführt: {reason}"
        )
        await log_event(
            interaction.guild,
            "Moderation",
            f"Mitglied: {member.mention}\nModerator: {interaction.user.mention}\nGrund: {reason}",
        )
    except (discord.Forbidden, discord.HTTPException):
        log.exception("Moderationsaktion fehlgeschlagen")
        if not interaction.response.is_done():
            await interaction.response.send_message(
                "Aktion fehlgeschlagen; Rollen und Berechtigungen prüfen.", ephemeral=True
            )


@bot.event
async def setup_hook():
    await initialize_database()
    log.info("%d Slash-Befehle synchronisiert", len(await bot.tree.sync()))


@bot.event
async def on_ready():
    log.info("Angemeldet als %s", bot.user)


@bot.event
async def on_message(message):
    await evaluate_message_realtime(message)
    await bot.process_commands(message)


@bot.event
async def on_message_edit(before, after):
    if before.content != after.content:
        await evaluate_message_realtime(after)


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
        await channel.send(
            format_template(s["welcome_message"], member),
            allowed_mentions=discord.AllowedMentions.none(),
        )

    await log_event(member.guild, "Beitritt", f"{member} (`{member.id}`) ist beigetreten.")

    if as_bool(s.get("raid_enabled", 0)):
        q = joins[member.guild.id]
        now = discord.utils.utcnow().timestamp()
        window = max(1, int(s.get("raid_window_seconds", 30)))
        count_limit = max(2, int(s.get("raid_join_count", 8)))
        while q and now - q[0] > window:
            q.popleft()
        q.append(now)
        if len(q) >= count_limit:
            await log_event(
                member.guild,
                "Raidverdacht",
                f"{len(q)} Beitritte innerhalb von {window}s erkannt.",
                color=discord.Color.red(),
            )
            if as_bool(s.get("raid_realtime_ban", 1)):
                await realtime_ban(
                    member,
                    reason=f"Raid-Schutz ({len(q)} Beitritte in {window}s)",
                    delete_message_seconds=0,
                )


@bot.event
async def on_member_remove(member):
    s = await get_settings(member.guild.id)
    cid = int(s.get("leave_channel_id") or 0)
    channel = member.guild.get_channel(cid) if cid else None
    if isinstance(channel, discord.TextChannel):
        await channel.send(
            format_template(s["leave_message"], member),
            allowed_mentions=discord.AllowedMentions.none(),
        )
    await log_event(member.guild, "Austritt", f"{member} (`{member.id}`) hat den Server verlassen.")


@bot.event
async def on_member_update(before, after):
    if before.roles == after.roles:
        return
    s = await get_settings(after.guild.id)
    if as_bool(s.get("team_role_changes_enabled", 0)):
        added = [r.name for r in after.roles if r not in before.roles]
        removed = [r.name for r in before.roles if r not in after.roles]
        await log_event(
            after.guild,
            "Rollenänderung",
            f"{after.mention}\nHinzugefügt: {', '.join(added) or '—'}\nEntfernt: {', '.join(removed) or '—'}",
        )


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

    if as_bool(s.get("voice_xp_enabled", 0)) and before.channel and after.channel and before.channel == after.channel:
        async with aiosqlite.connect(DATABASE_PATH) as db:
            await db.execute(
                """INSERT INTO voice_xp(guild_id, user_id, xp) VALUES(?, ?, ?)
                   ON CONFLICT(guild_id, user_id) DO UPDATE SET xp = xp + excluded.xp""",
                (member.guild.id, member.id, int(s.get("voice_xp_per_minute", 1))),
            )
            await db.commit()


@bot.tree.command(name="echtzeit_ban_config", description="Konfiguriert Echtzeit-Bans für Filter und Honeypot.")
@app_commands.default_permissions(administrator=True)
async def echtzeit_ban_config(
    interaction: discord.Interaction,
    links_ban: bool | None = None,
    spam_ban: bool | None = None,
    honeypot_ban: bool | None = None,
    raid_ban: bool | None = None,
):
    if not interaction.guild:
        return await interaction.response.send_message("Nur auf einem Server verfügbar.", ephemeral=True)

    updates = {}
    if links_ban is not None:
        updates["links_realtime_ban"] = 1 if links_ban else 0
    if spam_ban is not None:
        updates["spam_realtime_ban"] = 1 if spam_ban else 0
    if honeypot_ban is not None:
        updates["honeypot_realtime_ban"] = 1 if honeypot_ban else 0
    if raid_ban is not None:
        updates["raid_realtime_ban"] = 1 if raid_ban else 0

    s = await update_settings(interaction.guild.id, updates) if updates else await get_settings(interaction.guild.id)
    await interaction.response.send_message(
        (
            f"**Echtzeit-Ban aktiv bei:**\n"
            f"• Links: `{'Ja' if as_bool(s.get('links_realtime_ban')) else 'Nein'}`\n"
            f"• Spam: `{'Ja' if as_bool(s.get('spam_realtime_ban')) else 'Nein'}`\n"
            f"• Honeypot: `{'Ja' if as_bool(s.get('honeypot_realtime_ban')) else 'Nein'}`\n"
            f"• Raid: `{'Ja' if as_bool(s.get('raid_realtime_ban')) else 'Nein'}`"
        ),
        ephemeral=True,
    )


@bot.tree.command(name="timeout", description="Gibt einem Mitglied einen Timeout.")
@app_commands.describe(mitglied="Mitglied", minuten="Minuten", grund="Grund")
async def timeout_cmd(
    interaction: discord.Interaction,
    mitglied: discord.Member,
    minuten: app_commands.Range[int, 1, 40320],
    grund: str = "Kein Grund angegeben",
):
    await moderate(
        interaction,
        mitglied,
        "moderate_members",
        lambda: mitglied.timeout(timedelta(minutes=minuten), reason=grund),
        grund,
    )


@bot.tree.command(name="kick", description="Wirft ein Mitglied vom Server.")
async def kick_cmd(
    interaction: discord.Interaction,
    mitglied: discord.Member,
    grund: str = "Kein Grund angegeben",
):
    await moderate(
        interaction,
        mitglied,
        "kick_members",
        lambda: mitglied.kick(reason=grund),
        grund,
    )


@bot.tree.command(name="ban", description="Bannt ein Mitglied vom Server.")
async def ban_cmd(
    interaction: discord.Interaction,
    mitglied: discord.Member,
    grund: str = "Kein Grund angegeben",
):
    await moderate(
        interaction,
        mitglied,
        "ban_members",
        lambda: mitglied.ban(reason=grund),
        grund,
    )


@bot.tree.command(name="warn", description="Vermerkt eine Verwarnung.")
async def warn_cmd(interaction: discord.Interaction, mitglied: discord.Member, grund: str):
    if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.moderate_members:
        return await interaction.response.send_message(
            "Dir fehlt Mitglieder moderieren.", ephemeral=True
        )
    problem = await valid_target(interaction, mitglied)
    if problem:
        return await interaction.response.send_message(problem, ephemeral=True)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute(
            "INSERT INTO warnings(guild_id, user_id, moderator_id, reason, created_at) VALUES(?, ?, ?, ?, ?)",
            (
                interaction.guild_id,
                mitglied.id,
                interaction.user.id,
                grund,
                discord.utils.utcnow().isoformat(),
            ),
        )
        await db.commit()
    await interaction.response.send_message(
        f"{mitglied.mention} verwarnt (ID `{cur.lastrowid}`). Grund: {grund}"
    )
    await log_event(
        interaction.guild,
        "Verwarnung",
        f"Mitglied: {mitglied.mention}\nModerator: {interaction.user.mention}\nGrund: {grund}",
    )


@bot.tree.command(name="warnungen", description="Zeigt Verwarnungen eines Mitglieds.")
async def warnungen(interaction: discord.Interaction, mitglied: discord.Member):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute(
            "SELECT id, moderator_id, reason, created_at FROM warnings WHERE guild_id=? AND user_id=? ORDER BY id DESC LIMIT 10",
            (interaction.guild_id, mitglied.id),
        )
        rows = await cur.fetchall()
    text = (
        "\n".join(
            f"#{r[0]} — {r[2]} (Moderator <@{r[1]}>, {r[3][:10]})" for r in rows
        )
        or "Keine Verwarnungen gefunden."
    )
    await interaction.response.send_message(text[:1900], ephemeral=True)


@bot.tree.command(name="warnung_loeschen", description="Löscht eine Verwarnung anhand ihrer ID.")
async def warnung_loeschen(interaction: discord.Interaction, warnungs_id: int):
    if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.moderate_members:
        return await interaction.response.send_message(
            "Dir fehlt Mitglieder moderieren.", ephemeral=True
        )
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute(
            "DELETE FROM warnings WHERE id=? AND guild_id=?",
            (warnungs_id, interaction.guild_id),
        )
        await db.commit()
    await interaction.response.send_message(
        "Verwarnung gelöscht." if cur.rowcount else "Verwarnungs-ID nicht gefunden.",
        ephemeral=True,
    )


def run_dashboard():
    serve(
        dashboard_app,
        host="0.0.0.0",
        port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))),
        threads=4,
    )


if __name__ == "__main__":
    Thread(target=run_dashboard, name="nexora-dashboard", daemon=True).start()
    bot.run(TOKEN)
