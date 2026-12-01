"""Nexora Discord bot runtime.

Implemented modules are intentionally limited to the features wired in this file;
unused dashboard fields are configuration placeholders, not active security controls.
"""
import asyncio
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
from discord.ext import commands, tasks
from discord.ui import Button, View
from dotenv import load_dotenv
from waitress import serve

from dashboard import app as dashboard_app

load_dotenv()
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("nexora")
TOKEN = os.getenv("DISCORD_TOKEN")
DATABASE_PATH = os.getenv("DATABASE_PATH", "nxrs.db")
FALLBACK_MOD_LOG_CHANNEL_ID = int(os.getenv("MOD_LOG_CHANNEL_ID", "0") or 0)
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN fehlt.")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.voice_states = True
intents.reactions = True
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

LINK_RE = re.compile(r"(?:https?://|www\.|discord\.gg/|discord\.com/invite/)\S+", re.I)
message_times = defaultdict(deque)
join_times = defaultdict(deque)
last_xp_at = {}
counting_locks = defaultdict(asyncio.Lock)

DEFAULTS = {
    "mod_log_channel_id": "", "welcome_enabled": 1, "welcome_channel_id": "",
    "welcome_message": "Willkommen {user} auf {server}!", "leave_enabled": 1,
    "leave_channel_id": "", "leave_message": "{user} hat {server} verlassen.",
    "autorole_enabled": 1, "autorole_id": "", "autorole_bot_id": "",
    "links_enabled": 0, "links_realtime_ban": 0, "badwords_enabled": 0,
    "badwords_list": "", "spam_enabled": 0, "spam_limit": 5,
    "spam_window_seconds": 8, "spam_realtime_ban": 0,
    "raid_enabled": 0, "raid_join_count": 8, "raid_window_seconds": 30,
    "raid_realtime_ban": 0, "min_account_days": 0,
    "honeypot_enabled": 0, "honeypot_channel_id": "", "honeypot_realtime_ban": 0,
    "antinuke_enabled": 0, "antinuke_max_actions": 3,
    "antinuke_quarantine_role_id": "", "antinuke_log_channel_id": "",
    "verification_role_id": "", "captcha_enabled": 0,
    "reaction_roles_enabled": 0, "reaction_roles": "[]",
    "voice_xp_enabled": 0, "voice_xp_per_minute": 1,
    "level_enabled": 0, "text_xp_per_msg": 18, "xp_cap_per_hour": 500,
    "level_up_channel_id": "", "level_excluded_channel_id": "",
    "suggestions_enabled": 0, "suggestions_channel_id": "",
    "suggestions_auto_thread": 1, "starboard_enabled": 0,
    "starboard_channel_id": "", "starboard_min_stars": 5,
    "counting_enabled": 0, "counting_channel_id": "", "counting_reset_on_error": 0,
    "ticket_category_id": "", "ticket_support_role_id": "",
    "tickets_enabled": 0, "team_roles": "", "slowmode_enabled": 0,
    "slowmode_channel_id": "", "slowmode_max_sec": 15,
    "audit_logs_enabled": 0, "audit_msg_channel_id": "",
    "audit_voice_channel_id": "", "webhook_guard_enabled": 0,
    "webhook_sec_channel_id": "", "webhook_block_unauth": 0,
}


def truthy(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value).strip().lower() in {"1", "true", "yes", "on", "ja"}


def safe_int(value, default=0, minimum=None, maximum=None):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return default
    if minimum is not None:
        value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value


async def initialize_database():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS guild_config (
            guild_id TEXT PRIMARY KEY, config_json TEXT NOT NULL DEFAULT '{}')""")
        await db.execute("""CREATE TABLE IF NOT EXISTS warnings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, moderator_id INTEGER NOT NULL,
            reason TEXT NOT NULL, created_at TEXT NOT NULL)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS voice_xp (
            guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL, xp INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(guild_id,user_id))""")
        await db.execute("""CREATE TABLE IF NOT EXISTS text_xp (
            guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL, xp INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(guild_id,user_id))""")
        await db.execute("""CREATE TABLE IF NOT EXISTS counting (
            guild_id INTEGER PRIMARY KEY, number INTEGER NOT NULL DEFAULT 0,
            last_user INTEGER NOT NULL DEFAULT 0)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS member_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id TEXT NOT NULL,
            event_type TEXT NOT NULL CHECK(event_type IN ('join','leave')),
            created_at INTEGER NOT NULL)""")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_member_events_guild_time ON member_events(guild_id,event_type,created_at)")
        await db.commit()


async def get_settings(guild_id):
    config = DEFAULTS.copy()
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("SELECT config_json FROM guild_config WHERE guild_id=?", (str(guild_id),))
        row = await cur.fetchone()
    if row:
        try:
            saved = json.loads(row[0])
            if isinstance(saved, dict):
                config.update(saved)
        except (ValueError, TypeError):
            log.exception("Invalid settings for guild %s", guild_id)
    return config


async def update_settings(guild_id, updates):
    config = await get_settings(guild_id)
    config.update(updates)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""INSERT INTO guild_config(guild_id,config_json) VALUES(?,?)
            ON CONFLICT(guild_id) DO UPDATE SET config_json=excluded.config_json""",
            (str(guild_id), json.dumps(config, ensure_ascii=False)))
        await db.commit()
    return config


async def send_log(guild, title, description, *, security=False, color=None):
    if guild is None:
        return
    settings = await get_settings(guild.id)
    raw_id = settings.get("antinuke_log_channel_id") if security else ""
    raw_id = raw_id or settings.get("mod_log_channel_id") or FALLBACK_MOD_LOG_CHANNEL_ID
    channel = guild.get_channel(safe_int(raw_id))
    if not isinstance(channel, (discord.TextChannel, discord.Thread)):
        return
    try:
        embed = discord.Embed(title=title, description=str(description)[:4000],
                              color=color or (discord.Color.red() if security else discord.Color.orange()),
                              timestamp=discord.utils.utcnow())
        await channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
    except discord.HTTPException:
        log.exception("Could not send moderation log")


def format_template(template, member):
    return (str(template).replace("{user}", member.mention)
            .replace("{server}", member.guild.name)
            .replace("{memberCount}", str(member.guild.member_count or 0))[:1900])


def protected_member(member, settings):
    if member.bot or member.id == member.guild.owner_id:
        return True
    if bot.user and member.id == bot.user.id:
        return True
    perms = member.guild_permissions
    if perms.administrator or perms.ban_members or perms.kick_members or perms.manage_guild:
        return True
    ids = {int(x.strip()) for x in str(settings.get("team_roles", "")).split(",") if x.strip().isdigit()}
    return any(role.id in ids for role in member.roles)


def bot_can_moderate(guild, member, permission):
    me = guild.me
    return bool(me and getattr(me.guild_permissions, permission, False) and me.top_role > member.top_role)


async def enforce_ban(member, reason, message=None, delete_seconds=3600):
    settings = await get_settings(member.guild.id)
    if protected_member(member, settings) or not bot_can_moderate(member.guild, member, "ban_members"):
        return False
    try:
        if message:
            try:
                await message.delete()
            except discord.HTTPException:
                pass
        try:
            await member.send(f"Du wurdest auf **{member.guild.name}** gebannt. Grund: {reason}")
        except discord.HTTPException:
            pass
        await member.ban(reason=f"Nexora AutoMod: {reason}"[:512], delete_message_seconds=delete_seconds)
        await send_log(member.guild, "Automatischer Ban", f"Mitglied: {member} (`{member.id}`)\nGrund: {reason}", security=True)
        return True
    except discord.HTTPException:
        log.exception("Auto-ban failed for %s", member.id)
        return False


async def handle_violation(message, settings, reason, may_ban=False):
    member = message.author
    if may_ban and await enforce_ban(member, reason, message):
        return
    try:
        await message.delete()
    except discord.HTTPException:
        pass
    await send_log(message.guild, "AutoMod: Nachricht entfernt",
                   f"{member.mention} in {message.channel.mention}\nGrund: {reason}", security=True)


async def record_member_event(guild_id, event_type):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT INTO member_events(guild_id,event_type,created_at) VALUES(?,?,strftime('%s','now'))",
                         (str(guild_id), event_type))
        await db.commit()


async def recent_audit_actor(guild, action):
    """Return the matching recent audit actor; requires View Audit Log permission."""
    try:
        await asyncio.sleep(1.2)  # Discord writes audit entries asynchronously.
        async for entry in guild.audit_logs(limit=6, action=action):
            if (discord.utils.utcnow() - entry.created_at).total_seconds() <= 12:
                return entry.user
    except (discord.Forbidden, discord.HTTPException):
        log.warning("Cannot inspect audit log for guild %s", guild.id)
    return None


async def handle_destructive_action(guild, action, subject):
    settings = await get_settings(guild.id)
    if not truthy(settings.get("antinuke_enabled")):
        return
    actor = await recent_audit_actor(guild, action)
    if actor is None or actor.bot or actor.id == guild.owner_id:
        return
    window = join_times[(guild.id, f"audit:{actor.id}")]
    now = discord.utils.utcnow().timestamp()
    while window and now - window[0] > 60:
        window.popleft()
    window.append(now)
    limit = safe_int(settings.get("antinuke_max_actions"), 3, 1, 20)
    await send_log(guild, "Anti-Nuke: destruktive Aktion",
                   f"Akteur: {actor} (`{actor.id}`)\nAktion: {action.name}\nObjekt: {subject}\nAktionen in 60s: {len(window)}/{limit}",
                   security=True)
    if len(window) < limit:
        return
    member = guild.get_member(actor.id)
    if member is None:
        try:
            member = await guild.fetch_member(actor.id)
        except discord.HTTPException:
            return
    if protected_member(member, settings):
        return
    quarantine_id = safe_int(settings.get("antinuke_quarantine_role_id"))
    quarantine = guild.get_role(quarantine_id) if quarantine_id else None
    try:
        if quarantine and guild.me and guild.me.top_role > quarantine:
            await member.add_roles(quarantine, reason="Nexora Anti-Nuke action threshold")
            result = f"Quarantäne-Rolle {quarantine.name} vergeben."
        elif bot_can_moderate(guild, member, "moderate_members"):
            await member.timeout(timedelta(minutes=10), reason="Nexora Anti-Nuke action threshold")
            result = "10-Minuten-Timeout erteilt."
        else:
            result = "Konnte Akteur nicht einschränken: Bot-Rolle/Berechtigungen prüfen."
    except discord.HTTPException:
        result = "Einschränkung fehlgeschlagen: Bot-Rolle/Berechtigungen prüfen."
    window.clear()
    await send_log(guild, "Anti-Nuke: Schutzmaßnahme", f"Akteur: {actor}\n{result}", security=True)


class VerifyView(View):
    def __init__(self, role_id):
        super().__init__(timeout=None)
        self.role_id = role_id

    @discord.ui.button(label="Verifizieren", style=discord.ButtonStyle.success, custom_id="nexora:verify")
    async def verify(self, interaction: discord.Interaction, button: Button):
        settings = await get_settings(interaction.guild_id)
        role_id = safe_int(settings.get("verification_role_id"))
        role = interaction.guild.get_role(role_id) if interaction.guild and role_id else None
        if not role:
            return await interaction.response.send_message("Die Verifizierungsrolle ist nicht konfiguriert.", ephemeral=True)
        try:
            await interaction.user.add_roles(role, reason="Nexora verification")
            await interaction.response.send_message("Du bist verifiziert.", ephemeral=True)
        except discord.HTTPException:
            await interaction.response.send_message("Rolle konnte nicht vergeben werden. Bot-Rolle prüfen.", ephemeral=True)


class TicketView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Ticket erstellen", style=discord.ButtonStyle.primary, custom_id="nexora:ticket")
    async def create_ticket(self, interaction: discord.Interaction, button: Button):
        if not interaction.guild:
            return await interaction.response.send_message("Nur auf einem Server verfügbar.", ephemeral=True)
        settings = await get_settings(interaction.guild.id)
        category = interaction.guild.get_channel(safe_int(settings.get("ticket_category_id")))
        if not isinstance(category, discord.CategoryChannel):
            category = None
        existing = discord.utils.get(interaction.guild.text_channels, topic=f"nexora-ticket:{interaction.user.id}")
        if existing:
            return await interaction.response.send_message(f"Du hast bereits ein Ticket: {existing.mention}", ephemeral=True)
        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
        }
        if interaction.guild.me:
            overwrites[interaction.guild.me] = discord.PermissionOverwrite(view_channel=True, manage_channels=True, send_messages=True)
        role = interaction.guild.get_role(safe_int(settings.get("ticket_support_role_id")))
        if role:
            overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        try:
            channel = await interaction.guild.create_text_channel(
                f"ticket-{interaction.user.name}"[:100], category=category,
                topic=f"nexora-ticket:{interaction.user.id}", overwrites=overwrites)
            await interaction.response.send_message(f"Ticket erstellt: {channel.mention}", ephemeral=True)
            await channel.send(f"Hallo {interaction.user.mention}, beschreibe bitte dein Anliegen.")
        except discord.HTTPException:
            await interaction.response.send_message("Ticket konnte nicht erstellt werden.", ephemeral=True)


@bot.event
async def setup_hook():
    await initialize_database()
    bot.add_view(TicketView())
    bot.add_view(VerifyView(0))
    await bot.tree.sync()
    voice_xp_loop.start()
    log.info("Nexora ready: slash commands synced")


@bot.event
async def on_ready():
    log.info("Angemeldet als %s (%s)", bot.user, bot.user.id if bot.user else "?")


@bot.event
async def on_member_join(member):
    settings = await get_settings(member.guild.id)
    await record_member_event(member.guild.id, "join")
    days = safe_int(settings.get("min_account_days"), 0, 0, 365)
    age_days = (discord.utils.utcnow() - member.created_at).days
    if days and age_days < days:
        await send_log(member.guild, "Junges Konto beigetreten",
                       f"{member.mention} (`{member.id}`), Kontoalter {age_days} Tage (Minimum {days}).", security=True)
        qrole = member.guild.get_role(safe_int(settings.get("antinuke_quarantine_role_id")))
        if qrole and member.guild.me and member.guild.me.top_role > qrole:
            try:
                await member.add_roles(qrole, reason="Account younger than configured minimum")
            except discord.HTTPException:
                pass

    role_key = "autorole_bot_id" if member.bot else "autorole_id"
    if truthy(settings.get("autorole_enabled")):
        role = member.guild.get_role(safe_int(settings.get(role_key)))
        if role:
            try:
                await member.add_roles(role, reason="Nexora auto role")
            except discord.HTTPException:
                log.exception("Autorole failed")
    channel = member.guild.get_channel(safe_int(settings.get("welcome_channel_id")))
    if truthy(settings.get("welcome_enabled")) and isinstance(channel, discord.TextChannel):
        await channel.send(format_template(settings.get("welcome_message", DEFAULTS["welcome_message"]), member),
                           allowed_mentions=discord.AllowedMentions.none())
    await send_log(member.guild, "Mitglied beigetreten", f"{member} (`{member.id}`)")

    if truthy(settings.get("raid_enabled")):
        q = join_times[member.guild.id]
        now = discord.utils.utcnow().timestamp()
        seconds = safe_int(settings.get("raid_window_seconds"), 30, 5, 300)
        while q and now - q[0] > seconds:
            q.popleft()
        q.append(now)
        threshold = safe_int(settings.get("raid_join_count"), 8, 2, 50)
        if len(q) >= threshold:
            await send_log(member.guild, "Raidverdacht", f"{len(q)} Beitritte innerhalb von {seconds} Sekunden.", security=True)
            if truthy(settings.get("raid_realtime_ban")):
                await enforce_ban(member, "Raid-Schutz", delete_seconds=0)


@bot.event
async def on_member_remove(member):
    await record_member_event(member.guild.id, "leave")
    settings = await get_settings(member.guild.id)
    channel = member.guild.get_channel(safe_int(settings.get("leave_channel_id")))
    if truthy(settings.get("leave_enabled")) and isinstance(channel, discord.TextChannel):
        await channel.send(format_template(settings.get("leave_message", DEFAULTS["leave_message"]), member),
                           allowed_mentions=discord.AllowedMentions.none())
    await send_log(member.guild, "Mitglied hat den Server verlassen", f"{member} (`{member.id}`)")


@bot.event
async def on_message(message):
    if message.guild and not message.author.bot and isinstance(message.author, discord.Member):
        settings = await get_settings(message.guild.id)
        member = message.author
        if not protected_member(member, settings):
            channel_id = str(message.channel.id)
            if (truthy(settings.get("honeypot_enabled")) and channel_id == str(settings.get("honeypot_channel_id", ""))):
                if truthy(settings.get("honeypot_realtime_ban")):
                    await enforce_ban(member, "Honeypot ausgelöst", message, 86400)
                else:
                    await handle_violation(message, settings, "Honeypot ausgelöst")
            else:
                reason = None
                ban = False
                content = message.content or ""
                if truthy(settings.get("links_enabled")) and LINK_RE.search(content):
                    reason, ban = "Link-/Einladungsfilter", truthy(settings.get("links_realtime_ban"))
                blocked = [w.strip().lower() for w in str(settings.get("badwords_list", "")).split(",") if w.strip()]
                if not reason and truthy(settings.get("badwords_enabled")) and any(w in content.lower() for w in blocked):
                    reason = "Wortfilter"
                if truthy(settings.get("spam_enabled")):
                    key = (message.guild.id, member.id)
                    q = message_times[key]
                    now = discord.utils.utcnow().timestamp()
                    window = safe_int(settings.get("spam_window_seconds"), 8, 1, 120)
                    while q and now - q[0] > window:
                        q.popleft()
                    q.append(now)
                    if len(q) >= safe_int(settings.get("spam_limit"), 5, 2, 25):
                        q.clear()
                        reason = reason or "Nachrichten-Spam"
                        ban = ban or truthy(settings.get("spam_realtime_ban"))
                if reason:
                    await handle_violation(message, settings, reason, may_ban=ban)

            # Dashboard-configured slowmode is applied only to the selected channel.
            if truthy(settings.get("slowmode_enabled")) and str(message.channel.id) == str(settings.get("slowmode_channel_id", "")):
                slow = safe_int(settings.get("slowmode_max_sec"), 15, 1, 21600)
                if isinstance(message.channel, discord.TextChannel) and message.channel.slowmode_delay < slow:
                    try:
                        await message.channel.edit(slowmode_delay=slow, reason="Nexora Smart Slowmode")
                    except discord.HTTPException:
                        pass

            if truthy(settings.get("suggestions_enabled")) and channel_id == str(settings.get("suggestions_channel_id", "")):
                try:
                    await message.add_reaction("👍")
                    await message.add_reaction("👎")
                    if truthy(settings.get("suggestions_auto_thread")):
                        await message.create_thread(name=f"Vorschlag: {member.display_name}"[:100])
                except discord.HTTPException:
                    pass

            if truthy(settings.get("counting_enabled")) and channel_id == str(settings.get("counting_channel_id", "")):
                async with counting_locks[message.guild.id]:
                    async with aiosqlite.connect(DATABASE_PATH) as db:
                        cur = await db.execute("SELECT number,last_user FROM counting WHERE guild_id=?", (message.guild.id,))
                        row = await cur.fetchone()
                        current, last_user = row if row else (0, 0)
                        try:
                            submitted = int(content.strip())
                        except ValueError:
                            submitted = -1
                        if submitted != current + 1 or last_user == member.id:
                            if truthy(settings.get("counting_reset_on_error")):
                                current, last_user = 0, 0
                                await db.execute("INSERT INTO counting(guild_id,number,last_user) VALUES(?,?,?) ON CONFLICT(guild_id) DO UPDATE SET number=0,last_user=0", (message.guild.id, 0, 0))
                            try:
                                await message.delete()
                            except discord.HTTPException:
                                pass
                        else:
                            await db.execute("INSERT INTO counting(guild_id,number,last_user) VALUES(?,?,?) ON CONFLICT(guild_id) DO UPDATE SET number=excluded.number,last_user=excluded.last_user", (message.guild.id, submitted, member.id))
                        await db.commit()

            if truthy(settings.get("level_enabled")) and channel_id != str(settings.get("level_excluded_channel_id", "")):
                key = (message.guild.id, member.id)
                now = discord.utils.utcnow().timestamp()
                if now - last_xp_at.get(key, 0) >= 60:
                    last_xp_at[key] = now
                    amount = safe_int(settings.get("text_xp_per_msg"), 18, 1, 250)
                    async with aiosqlite.connect(DATABASE_PATH) as db:
                        await db.execute("INSERT INTO text_xp(guild_id,user_id,xp) VALUES(?,?,?) ON CONFLICT(guild_id,user_id) DO UPDATE SET xp=xp+excluded.xp", (message.guild.id, member.id, amount))
                        await db.commit()
                        cur = await db.execute("SELECT xp FROM text_xp WHERE guild_id=? AND user_id=?", (message.guild.id, member.id))
                        row = await cur.fetchone()
                    xp = row[0] if row else 0
                    old_level = int(((xp - amount) / 500) ** 0.5)
                    level = int((xp / 500) ** 0.5)
                    target = message.guild.get_channel(safe_int(settings.get("level_up_channel_id")))
                    if level > old_level and isinstance(target, discord.TextChannel):
                        await target.send(f"🎉 {member.mention} ist jetzt Level **{level}**!")
    await bot.process_commands(message)


@bot.event
async def on_message_edit(before, after):
    if before.guild and before.content != after.content and after.guild:
        settings = await get_settings(after.guild.id)
        if truthy(settings.get("audit_logs_enabled")):
            target = after.guild.get_channel(safe_int(settings.get("audit_msg_channel_id")))
            if isinstance(target, discord.TextChannel):
                await target.send(embed=discord.Embed(title="Nachricht bearbeitet", description=f"{after.author.mention} in {after.channel.mention}\nVorher: {(before.content or '[leer]')[:900]}\nNachher: {(after.content or '[leer]')[:900]}"))


@bot.event
async def on_raw_message_delete(payload):
    guild = bot.get_guild(payload.guild_id) if payload.guild_id else None
    if not guild:
        return
    settings = await get_settings(guild.id)
    if not truthy(settings.get("audit_logs_enabled")):
        return
    channel = guild.get_channel(safe_int(settings.get("audit_msg_channel_id")))
    cached = payload.cached_message
    if isinstance(channel, discord.TextChannel):
        desc = f"Kanal-ID: {payload.channel_id}\nNachricht-ID: {payload.message_id}"
        if cached:
            desc += f"\nAutor: {cached.author}\nInhalt: {(cached.content or '[leer]')[:900]}"
        await channel.send(embed=discord.Embed(title="Nachricht gelöscht", description=desc))


@bot.event
async def on_raw_reaction_add(payload):
    if not payload.guild_id or (bot.user and payload.user_id == bot.user.id):
        return
    guild = bot.get_guild(payload.guild_id)
    if not guild:
        return
    settings = await get_settings(guild.id)
    if truthy(settings.get("reaction_roles_enabled")):
        try:
            mappings = json.loads(settings.get("reaction_roles", "[]"))
        except (ValueError, TypeError):
            mappings = []
        for item in mappings if isinstance(mappings, list) else []:
            if not isinstance(item, dict) or str(item.get("emoji")) != str(payload.emoji):
                continue
            role = guild.get_role(safe_int(item.get("role_id")))
            member = guild.get_member(payload.user_id)
            if role and member and not member.bot:
                try:
                    await member.add_roles(role, reason="Nexora reaction role")
                except discord.HTTPException:
                    log.exception("Reaction role add failed")
            break
    if truthy(settings.get("starboard_enabled")):
        target = guild.get_channel(safe_int(settings.get("starboard_channel_id")))
        source = guild.get_channel(payload.channel_id)
        if not isinstance(target, discord.TextChannel) or not isinstance(source, discord.TextChannel) or target.id == source.id:
            return
        try:
            msg = await source.fetch_message(payload.message_id)
            reaction = discord.utils.get(msg.reactions, emoji=payload.emoji)
            if reaction and reaction.count >= safe_int(settings.get("starboard_min_stars"), 5, 1, 50):
                embed = discord.Embed(description=msg.content[:4000] or "[Anhang/Embed]", color=discord.Color.gold())
                embed.set_author(name=str(msg.author), icon_url=msg.author.display_avatar.url)
                embed.add_field(name="Quelle", value=f"[Nachricht öffnen]({msg.jump_url})")
                if msg.attachments:
                    embed.set_image(url=msg.attachments[0].url)
                await target.send(embed=embed)
        except discord.HTTPException:
            pass


@bot.event
async def on_raw_reaction_remove(payload):
    if not payload.guild_id:
        return
    guild = bot.get_guild(payload.guild_id)
    if not guild:
        return
    settings = await get_settings(guild.id)
    if not truthy(settings.get("reaction_roles_enabled")):
        return
    try:
        mappings = json.loads(settings.get("reaction_roles", "[]"))
    except (ValueError, TypeError):
        mappings = []
    for item in mappings if isinstance(mappings, list) else []:
        if isinstance(item, dict) and str(item.get("emoji")) == str(payload.emoji):
            role = guild.get_role(safe_int(item.get("role_id")))
            member = guild.get_member(payload.user_id)
            if role and member and not member.bot:
                try:
                    await member.remove_roles(role, reason="Nexora reaction role removed")
                except discord.HTTPException:
                    log.exception("Reaction role remove failed")
            break


@bot.event
async def on_voice_state_update(member, before, after):
    settings = await get_settings(member.guild.id)
    if truthy(settings.get("audit_logs_enabled")):
        channel = member.guild.get_channel(safe_int(settings.get("audit_voice_channel_id")))
        if isinstance(channel, discord.TextChannel) and before.channel != after.channel:
            await channel.send(f"{member.mention}: {before.channel or '—'} → {after.channel or '—'}")


@bot.event
async def on_guild_channel_delete(channel):
    await handle_destructive_action(channel.guild, discord.AuditLogAction.channel_delete, channel.name)


@bot.event
async def on_guild_role_delete(role):
    await handle_destructive_action(role.guild, discord.AuditLogAction.role_delete, role.name)


@bot.event
async def on_webhooks_update(channel):
    settings = await get_settings(channel.guild.id)
    if not truthy(settings.get("webhook_guard_enabled")):
        return
    actor = await recent_audit_actor(channel.guild, discord.AuditLogAction.webhook_create)
    log_channel = channel.guild.get_channel(safe_int(settings.get("webhook_sec_channel_id")))
    if isinstance(log_channel, discord.TextChannel):
        await log_channel.send(f"Webhook-Änderung in {channel.mention}; Akteur: {actor or 'unbekannt'}")
    if actor and truthy(settings.get("webhook_block_unauth")) and actor.id != channel.guild.owner_id:
        if isinstance(actor, discord.Member) and not protected_member(actor, settings):
            if bot_can_moderate(channel.guild, actor, "moderate_members"):
                try:
                    await actor.timeout(timedelta(minutes=10), reason="Nexora webhook guard")
                except discord.HTTPException:
                    pass


@tasks.loop(minutes=1)
async def voice_xp_loop():
    for guild in bot.guilds:
        settings = await get_settings(guild.id)
        if not truthy(settings.get("voice_xp_enabled")):
            continue
        amount = safe_int(settings.get("voice_xp_per_minute"), 1, 1, 250)
        async with aiosqlite.connect(DATABASE_PATH) as db:
            for channel in guild.voice_channels:
                for member in channel.members:
                    if member.bot or not member.voice or member.voice.deaf or member.voice.self_deaf:
                        continue
                    await db.execute("INSERT INTO voice_xp(guild_id,user_id,xp) VALUES(?,?,?) ON CONFLICT(guild_id,user_id) DO UPDATE SET xp=xp+excluded.xp", (guild.id, member.id, amount))
            await db.commit()


@voice_xp_loop.before_loop
async def before_voice_xp():
    await bot.wait_until_ready()


async def ensure_target(interaction, member, permission):
    if not isinstance(interaction.user, discord.Member) or not getattr(interaction.user.guild_permissions, permission, False):
        await interaction.response.send_message("Dir fehlt die nötige Berechtigung.", ephemeral=True)
        return False
    if member.id in (interaction.user.id, interaction.guild.owner_id) or (bot.user and member.id == bot.user.id):
        await interaction.response.send_message("Dieses Mitglied ist kein gültiges Ziel.", ephemeral=True)
        return False
    if interaction.user.id != interaction.guild.owner_id and member.top_role >= interaction.user.top_role:
        await interaction.response.send_message("Deine Rolle muss über der Zielrolle liegen.", ephemeral=True)
        return False
    return True


@bot.tree.command(name="timeout", description="Gibt einem Mitglied einen Timeout.")
async def timeout_cmd(interaction: discord.Interaction, mitglied: discord.Member, minuten: app_commands.Range[int, 1, 40320], grund: str = "Kein Grund angegeben"):
    if not await ensure_target(interaction, mitglied, "moderate_members"):
        return
    if not bot_can_moderate(interaction.guild, mitglied, "moderate_members"):
        return await interaction.response.send_message("Bot-Rolle/Berechtigung reicht nicht aus.", ephemeral=True)
    try:
        await mitglied.timeout(timedelta(minutes=minuten), reason=grund[:500])
        await interaction.response.send_message(f"{mitglied.mention} erhielt einen Timeout.", ephemeral=True)
        await send_log(interaction.guild, "Timeout", f"{mitglied.mention}\nModerator: {interaction.user.mention}\nGrund: {grund}")
    except discord.HTTPException:
        await interaction.response.send_message("Timeout fehlgeschlagen.", ephemeral=True)


@bot.tree.command(name="kick", description="Wirft ein Mitglied vom Server.")
async def kick_cmd(interaction: discord.Interaction, mitglied: discord.Member, grund: str = "Kein Grund angegeben"):
    if not await ensure_target(interaction, mitglied, "kick_members"):
        return
    if not bot_can_moderate(interaction.guild, mitglied, "kick_members"):
        return await interaction.response.send_message("Bot-Rolle/Berechtigung reicht nicht aus.", ephemeral=True)
    try:
        await mitglied.kick(reason=grund[:500])
        await interaction.response.send_message(f"{mitglied} wurde entfernt.", ephemeral=True)
        await send_log(interaction.guild, "Kick", f"{mitglied}\nModerator: {interaction.user.mention}\nGrund: {grund}")
    except discord.HTTPException:
        await interaction.response.send_message("Kick fehlgeschlagen.", ephemeral=True)


@bot.tree.command(name="ban", description="Bannt ein Mitglied vom Server.")
async def ban_cmd(interaction: discord.Interaction, mitglied: discord.Member, grund: str = "Kein Grund angegeben"):
    if not await ensure_target(interaction, mitglied, "ban_members"):
        return
    if not bot_can_moderate(interaction.guild, mitglied, "ban_members"):
        return await interaction.response.send_message("Bot-Rolle/Berechtigung reicht nicht aus.", ephemeral=True)
    try:
        await mitglied.ban(reason=grund[:500])
        await interaction.response.send_message(f"{mitglied} wurde gebannt.", ephemeral=True)
        await send_log(interaction.guild, "Ban", f"{mitglied}\nModerator: {interaction.user.mention}\nGrund: {grund}")
    except discord.HTTPException:
        await interaction.response.send_message("Ban fehlgeschlagen.", ephemeral=True)


@bot.tree.command(name="warn", description="Vermerkt eine Verwarnung.")
async def warn_cmd(interaction: discord.Interaction, mitglied: discord.Member, grund: str):
    if not await ensure_target(interaction, mitglied, "moderate_members"):
        return
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("INSERT INTO warnings(guild_id,user_id,moderator_id,reason,created_at) VALUES(?,?,?,?,?)", (interaction.guild_id, mitglied.id, interaction.user.id, grund[:1000], discord.utils.utcnow().isoformat()))
        await db.commit()
    await interaction.response.send_message(f"Verwarnung #{cur.lastrowid} für {mitglied.mention} gespeichert.", ephemeral=True)
    await send_log(interaction.guild, "Verwarnung", f"Mitglied: {mitglied.mention}\nModerator: {interaction.user.mention}\nGrund: {grund}")


@bot.tree.command(name="warnungen", description="Zeigt die letzten Verwarnungen eines Mitglieds.")
async def warnungen(interaction: discord.Interaction, mitglied: discord.Member):
    if not interaction.user.guild_permissions.moderate_members:
        return await interaction.response.send_message("Dir fehlt Mitglieder moderieren.", ephemeral=True)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("SELECT id,moderator_id,reason,created_at FROM warnings WHERE guild_id=? AND user_id=? ORDER BY id DESC LIMIT 10", (interaction.guild_id, mitglied.id))
        rows = await cur.fetchall()
    text = "\n".join(f"#{r[0]} — {r[2]} (Moderator <@{r[1]}>, {r[3][:10]})" for r in rows) or "Keine Verwarnungen."
    await interaction.response.send_message(text[:1900], ephemeral=True)


@bot.tree.command(name="ticket", description="Sendet ein Ticket-Panel.")
async def ticket_panel(interaction: discord.Interaction):
    if not interaction.guild or not interaction.user.guild_permissions.manage_guild:
        return await interaction.response.send_message("Nur Server-Administratoren können ein Panel senden.", ephemeral=True)
    await interaction.response.send_message("**Support-Ticket**\nKlicke zum Erstellen eines privaten Tickets.", view=TicketView())


@bot.tree.command(name="verify", description="Sendet ein Verifizierungs-Panel.")
async def verify_panel(interaction: discord.Interaction):
    if not interaction.guild or not interaction.user.guild_permissions.manage_guild:
        return await interaction.response.send_message("Nur Server-Administratoren können ein Panel senden.", ephemeral=True)
    settings = await get_settings(interaction.guild_id)
    if not safe_int(settings.get("verification_role_id")):
        return await interaction.response.send_message("Zuerst im Dashboard eine Verifizierungsrolle setzen.", ephemeral=True)
    await interaction.response.send_message("**Server-Verifizierung**", view=VerifyView(safe_int(settings.get("verification_role_id"))))


@bot.tree.command(name="setup_status", description="Zeigt verfügbare und aktivierte Nexora-Sicherheitsregeln.")
async def setup_status(interaction: discord.Interaction):
    if not interaction.guild or not interaction.user.guild_permissions.manage_guild:
        return await interaction.response.send_message("Nur Server-Administratoren.", ephemeral=True)
    s = await get_settings(interaction.guild_id)
    keys = [("Linkfilter", "links_enabled"), ("Spamfilter", "spam_enabled"), ("Raid-Schutz", "raid_enabled"),
            ("Honeypot", "honeypot_enabled"), ("Anti-Nuke", "antinuke_enabled"), ("Audit-Logs", "audit_logs_enabled"),
            ("Webhook-Schutz", "webhook_guard_enabled")]
    lines = [f"{'✅' if truthy(s.get(key)) else '➖'} {name}" for name, key in keys]
    lines.append("Hinweis: Discord Developer Portal Intents und Bot-Berechtigungen separat aktivieren.")
    await interaction.response.send_message("\n".join(lines), ephemeral=True)


def run_dashboard():
    serve(dashboard_app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))), threads=8)


if __name__ == "__main__":
    Thread(target=run_dashboard, name="nexora-dashboard", daemon=True).start()
    bot.run(TOKEN)
