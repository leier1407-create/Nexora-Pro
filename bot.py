import asyncio
import json
import logging
import os
import re
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from threading import Thread

import aiosqlite
import discord
import requests
from discord import app_commands
from discord.ext import commands, tasks
from discord.ui import Button, View
from dotenv import load_dotenv
from waitress import serve

from dashboard import app as dashboard_app

load_dotenv()
logging.basicConfig(level=logging.INFO)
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

bot = commands.Bot(command_prefix="!", intents=intents)
bot.default_help_command = None

LINK_PATTERN = re.compile(r"(?:https?://|discord\.gg/|discord\.com/invite|www\.)\S+", re.I)
COUNTING_STATE = defaultdict(lambda: {"expected": 1, "last_user": None})
recent_bans = set()
voice_members = set()

DEFAULTS = {
    "mod_log_channel_id": "", "welcome_channel_id": "", "leave_channel_id": "",
    "welcome_message": "Willkommen {user} auf {server}!", "leave_message": "{user} hat den Server verlassen.",
    "links_enabled": 0, "links_realtime_ban": 0,
    "spam_enabled": 0, "spam_limit": 5, "spam_window_seconds": 8, "spam_realtime_ban": 0,
    "raid_enabled": 0, "raid_join_count": 8, "raid_window_seconds": 30, "raid_realtime_ban": 0,
    "honeypot_channel_id": "", "honeypot_realtime_ban": 0,
    "autorole_id": "", "autorole_enabled": 1,
    "captcha_enabled": 0, "captcha_channel_id": "", "verification_role_id": "",
    "reaction_roles": "[]", "reaction_roles_enabled": 0,
    "afk_channel_id": "",
    "voice_xp_enabled": 0, "voice_xp_per_minute": 1, "voice_role_id": "",
    "level_enabled": 0, "text_xp_per_msg": 18, "level_up_channel_id": "", "xp_cap_per_hour": 500,
    "suggestions_enabled": 0, "suggestions_channel_id": "", "suggestions_auto_thread": 1,
    "starboard_enabled": 0, "starboard_channel_id": "", "starboard_min_stars": 5,
    "counting_enabled": 0, "counting_channel_id": "", "counting_reset_on_error": 0,
    "birthday_enabled": 0, "birthday_channel_id": "", "birthday_role_id": "",
    "games_enabled": 0, "games_channel_id": "",
    "giveaway_enabled": 0, "giveaway_channel_id": "",
    "tickets_enabled": 0, "ticket_channel_id": "", "ticket_category_id": "",
    "ticket_support_role_id": "", "ticket_claim_admin_only": 1,
    "team_roles": "", "team_role_changes_enabled": 0,
    "badwords_enabled": 0, "badwords_list": "",
}

messages = defaultdict(lambda: deque(maxlen=100))
joins = defaultdict(lambda: deque(maxlen=200))


def as_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return int(value) != 0
    return str(value).strip().lower() in {"1", "true", "yes", "on", "ja"}


async def initialize_database():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS warnings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, moderator_id INTEGER NOT NULL,
            reason TEXT NOT NULL, created_at TEXT NOT NULL)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS guild_config (
            guild_id TEXT PRIMARY KEY, config_json TEXT NOT NULL DEFAULT '{}')""")
        await db.execute("""CREATE TABLE IF NOT EXISTS guild_settings (
            guild_id TEXT PRIMARY KEY, mod_log_channel_id TEXT NOT NULL DEFAULT '',
            welcome_channel_id TEXT NOT NULL DEFAULT '', leave_channel_id TEXT NOT NULL DEFAULT '',
            welcome_message TEXT NOT NULL DEFAULT 'Willkommen {user} auf {server}!',
            leave_message TEXT NOT NULL DEFAULT '{user} hat den Server verlassen.',
            links_enabled INTEGER NOT NULL DEFAULT 0, spam_enabled INTEGER NOT NOT NULL DEFAULT 0,
            spam_limit INTEGER NOT NULL DEFAULT 5, spam_window_seconds INTEGER NOT NULL DEFAULT 8)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS voice_xp (
            guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
            xp INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(guild_id, user_id))""")
        await db.execute("""CREATE TABLE IF NOT EXISTS text_xp (
            guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
            xp INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(guild_id, user_id))""")
        await db.execute("""CREATE TABLE IF NOT EXISTS member_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id TEXT NOT NULL,
            event_type TEXT NOT NULL, created_at INTEGER NOT NULL)""")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_member_events ON member_events(guild_id, event_type, created_at)")
        await db.execute("""CREATE TABLE IF NOT EXISTS counting (
            guild_id INTEGER PRIMARY KEY, number INTEGER NOT NULL DEFAULT 0,
            last_user INTEGER NOT NULL DEFAULT 0)""")
        await db.commit()


async def get_settings(guild_id):
    result = DEFAULTS.copy()
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("SELECT config_json FROM guild_config WHERE guild_id=?", (str(guild_id),))
        row = await cur.fetchone()
    if row:
        try:
            saved = json.loads(row[0])
            if isinstance(saved, dict):
                result.update(saved)
        except (TypeError, json.JSONDecodeError):
            log.exception("Ungültige Guild-Konfiguration: %s", guild_id)
    return result


async def update_settings(guild_id, updates):
    current = await get_settings(guild_id)
    current.update(updates)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""INSERT INTO guild_config(guild_id, config_json)
            VALUES(?, ?) ON CONFLICT(guild_id) DO UPDATE SET config_json=excluded.config_json""",
            (str(guild_id), json.dumps(current, ensure_ascii=False)))
        await db.commit()
    return current


async def log_event(guild, title, description, color=discord.Color.orange()):
    if guild is None:
        return
    settings = await get_settings(guild.id)
    try:
        channel_id = int(settings.get("mod_log_channel_id") or FALLBACK_MOD_LOG_CHANNEL_ID)
    except (TypeError, ValueError):
        return
    channel = guild.get_channel(channel_id) if channel_id else None
    if isinstance(channel, discord.TextChannel):
        try:
            await channel.send(embed=discord.Embed(
                title=title, description=description[:4000], color=color,
                timestamp=discord.utils.utcnow()))
        except discord.HTTPException:
            log.exception("Moderationslog konnte nicht gesendet werden")


def format_template(template, member):
    return str(template).replace("{user}", str(member)).replace("{server}", member.guild.name).replace("{memberCount}", str(member.guild.member_count or 0))[:1900]


def is_protected(member, guild, settings):
    if member.bot or member.id == guild.owner_id:
        return True
    if bot.user and member.id == bot.user.id:
        return True
    perms = member.guild_permissions
    if perms.administrator or perms.ban_members or perms.kick_members or perms.manage_messages:
        return True
    team_ids = {int(x.strip()) for x in str(settings.get("team_roles", "")).split(",") if x.strip().isdigit()}
    return any(role.id in team_ids for role in member.roles)


def can_ban(guild, member, settings):
    if is_protected(member, guild, settings):
        return False
    me = guild.me
    return bool(me and me.guild_permissions.ban_members and me.top_role > member.top_role)


async def realtime_ban(member, reason, source=None, delete_seconds=3600):
    settings = await get_settings(member.guild.id)
    if not can_ban(member.guild, member, settings):
        return False
    key = (member.guild.id, member.id)
    if key in recent_bans:
        return False
    recent_bans.add(key)
    try:
        if source:
            try:
                await source.delete()
            except discord.HTTPException:
                pass
        try:
            await member.send(f"Du wurdest von **{member.guild.name}** gebannt.\nGrund: {reason}")
        except discord.Forbidden:
            pass
        await member.ban(reason=f"[Nexora Auto-Mod] {reason}"[:512], delete_message_seconds=delete_seconds)
        await log_event(member.guild, "Echtzeit-Ban", f"Mitglied: {member.mention} (`{member.id}`)\nGrund: {reason}", discord.Color.red())
        return True
    except (discord.Forbidden, discord.HTTPException):
        log.exception("Echtzeit-Ban fehlgeschlagen")
        return False
    finally:
        bot.loop.call_later(5, recent_bans.discard, key)


async def dashboard_member_event(guild_id, event_type):
    port = int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000")))
    try:
        await asyncio.to_thread(requests.post, f"http://127.0.0.1:{port}/api/guilds/{guild_id}/member-event",
                                 headers={"Authorization": f"Bot {TOKEN}"}, json={"event_type": event_type}, timeout=3)
    except requests.RequestException:
        pass


async def valid_target(interaction, member):
    guild = interaction.guild
    moderator = interaction.user
    if guild is None or not isinstance(moderator, discord.Member):
        return "Nur auf einem Server verfügbar."
    if member.id in (moderator.id, guild.owner_id) or (bot.user and member.id == bot.user.id):
        return "Dieses Mitglied kann nicht als Ziel verwendet werden."
    if moderator.id != guild.owner_id and member.top_role >= moderator.top_role:
        return "Deine höchste Rolle muss über der Zielrolle liegen."
    if guild.me is None or member.top_role >= guild.me.top_role:
        return "Die Bot-Rolle muss über der Zielrolle liegen."
    return None


async def moderate(interaction, member, permission, action, reason):
    if not getattr(interaction.user.guild_permissions, permission, False):
        return await interaction.response.send_message("Dir fehlt die nötige Berechtigung.", ephemeral=True)
    problem = await valid_target(interaction, member)
    if problem:
        return await interaction.response.send_message(problem, ephemeral=True)
    try:
        await action()
        await interaction.response.send_message(f"Aktion ausgeführt: {reason}", ephemeral=True)
        await log_event(interaction.guild, "Moderation", f"Mitglied: {member.mention}\nModerator: {interaction.user.mention}\nGrund: {reason}")
    except (discord.Forbidden, discord.HTTPException):
        log.exception("Moderationsaktion fehlgeschlagen")
        if not interaction.response.is_done():
            await interaction.response.send_message("Aktion fehlgeschlagen. Prüfe Rollen und Berechtigungen.", ephemeral=True)


class VerificationView(View):
    def __init__(self, role_id):
        super().__init__(timeout=None)
        self.role_id = role_id

    @discord.ui.button(label="Server freischalten", style=discord.ButtonStyle.success, custom_id="nexora_verify")
    async def verify(self, interaction: discord.Interaction, button: Button):
        role = interaction.guild.get_role(self.role_id) if interaction.guild else None
        if role is None:
            return await interaction.response.send_message("Die Verifizierungsrolle ist nicht mehr gültig.", ephemeral=True)
        try:
            await interaction.user.add_roles(role, reason="Nexora Verification")
            await interaction.response.send_message("Du wurdest erfolgreich verifiziert.", ephemeral=True)
        except discord.HTTPException:
            await interaction.response.send_message("Die Rolle konnte nicht vergeben werden.", ephemeral=True)


class TicketView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Ticket erstellen", style=discord.ButtonStyle.primary, custom_id="nexora_ticket")
    async def create_ticket(self, interaction: discord.Interaction, button: Button):
        settings = await get_settings(interaction.guild.id)
        category = interaction.guild.get_channel(int(settings["ticket_category_id"] or 0)) if settings.get("ticket_category_id") else None
        if not isinstance(category, discord.CategoryChannel):
            category = None
        existing = discord.utils.get(interaction.guild.text_channels, topic=f"nexora-ticket:{interaction.user.id}")
        if existing:
            return await interaction.response.send_message(f"Du hast bereits ein Ticket: {existing.mention}", ephemeral=True)
        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            interaction.guild.me: discord.PermissionOverwrite(view_channel=True, manage_channels=True, send_messages=True),
        }
        if settings.get("ticket_support_role_id"):
            role = interaction.guild.get_role(int(settings["ticket_support_role_id"]))
            if role:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        try:
            channel = await interaction.guild.create_text_channel(
                f"ticket-{interaction.user.name}"[:100], category=category,
                topic=f"nexora-ticket:{interaction.user.id}", overwrites=overwrites)
            await interaction.response.send_message(f"Ticket erstellt: {channel.mention}", ephemeral=True)
            await channel.send(f"Hallo {interaction.user.mention}, beschreibe hier dein Anliegen. Ein Teammitglied wird sich melden.")
        except discord.HTTPException:
            await interaction.response.send_message("Ticket konnte nicht erstellt werden.", ephemeral=True)


@bot.event
async def setup_hook():
    await initialize_database()
    bot.add_view(TicketView())
    bot.add_view(VerificationView(0))
    log.info("%d Slash-Befehle synchronisiert", len(await bot.tree.sync()))
    if not voice_xp_loop.is_running():
        voice_xp_loop.start()


@bot.event
async def on_ready():
    log.info("Angemeldet als %s", bot.user)


@bot.event
async def on_member_join(member):
    settings = await get_settings(member.guild.id)
    await dashboard_member_event(member.guild.id, "join")

    if as_bool(settings.get("autorole_enabled", 1)):
        role_id = str(settings.get("autorole_id", ""))
        if role_id.isdecimal():
            role = member.guild.get_role(int(role_id))
            if role:
                try:
                    await member.add_roles(role, reason="Nexora Auto-Rolle")
                except discord.HTTPException:
                    log.exception("Autorolle fehlgeschlagen")

    channel = member.guild.get_channel(int(settings.get("welcome_channel_id") or 0))
    if isinstance(channel, discord.TextChannel):
        await channel.send(format_template(settings["welcome_message"], member), allowed_mentions=discord.AllowedMentions.none())

    await log_event(member.guild, "Mitglied beigetreten", f"{member.mention} (`{member.id}`) ist beigetreten.")

    if as_bool(settings.get("raid_enabled", 0)):
        q = joins[member.guild.id]
        now = discord.utils.utcnow().timestamp()
        window = max(5, int(settings.get("raid_window_seconds", 30) or 30))
        limit = max(2, int(settings.get("raid_join_count", 8) or 8))
        while q and now - q[0] > window:
            q.popleft()
        q.append(now)
        if len(q) >= limit:
            await log_event(member.guild, "Raidverdacht", f"{len(q)} Beitritte innerhalb {window}s.", discord.Color.red())
            if as_bool(settings.get("raid_realtime_ban", 0)):
                await realtime_ban(member, f"Raid-Schutz ({len(q)} Beitritte in {window}s)", delete_seconds=0)


@bot.event
async def on_member_remove(member):
    await dashboard_member_event(member.guild.id, "leave")
    settings = await get_settings(member.guild.id)
    channel = member.guild.get_channel(int(settings.get("leave_channel_id") or 0))
    if isinstance(channel, discord.TextChannel):
        await channel.send(format_template(settings["leave_message"], member), allowed_mentions=discord.AllowedMentions.none())
    await log_event(member.guild, "Mitglied verlassen", f"{member} (`{member.id}`) hat den Server verlassen.")


@bot.event
async def on_member_update(before, after):
    if before.roles == after.roles:
        return
    settings = await get_settings(after.guild.id)
    if as_bool(settings.get("team_role_changes_enabled", 0)):
        added = [r.name for r in after.roles if r not in before.roles]
        removed = [r.name for r in before.roles if r not in after.roles]
        await log_event(after.guild, "Rollenänderung", f"{after.mention}\nHinzugefügt: {', '.join(added) or '—'}\nEntfernt: {', '.join(removed) or '—'}")


async def evaluate_message(message):
    if not message.guild or message.author.bot or not isinstance(message.author, discord.Member):
        return
    settings = await get_settings(message.guild.id)
    member = message.author
    if is_protected(member, message.guild, settings):
        return

    honeypot = str(settings.get("honeypot_channel_id", "")).strip()
    if honeypot and str(message.channel.id) == honeypot:
        if as_bool(settings.get("honeypot_realtime_ban", 0)):
            await realtime_ban(member, "Honeypot-Kanal ausgelöst", message, 86400)
        else:
            await message.delete()
            await log_event(message.guild, "Honeypot", f"Nachricht von {member.mention} wurde entfernt.")
        return

    violation = None
    ban = False
    if as_bool(settings.get("links_enabled", 0)) and LINK_PATTERN.search(message.content or ""):
        violation, ban = "Link-Filter", as_bool(settings.get("links_realtime_ban", 0))

    badwords = str(settings.get("badwords_list", "")).lower()
    if as_bool(settings.get("badwords_enabled", 0)) and badwords:
        if any(word.strip() and word.strip() in message.content.lower() for word in badwords.split(",")):
            violation = violation or "Verbotene Wörter"

    if as_bool(settings.get("spam_enabled", 0)):
        q = messages[(message.guild.id, member.id)]
        now = discord.utils.utcnow().timestamp()
        window = max(1, int(settings.get("spam_window_seconds", 8) or 8))
        limit = max(2, int(settings.get("spam_limit", 5) or 5))
        while q and now - q[0] > window:
            q.popleft()
        q.append(now)
        if len(q) >= limit:
            q.clear()
            violation = violation or f"Spam-Filter ({limit} Nachrichten / {window}s)"
            ban = ban or as_bool(settings.get("spam_realtime_ban", 0))

    if violation:
        if ban:
            await realtime_ban(member, violation, message)
            return
        try:
            await message.delete()
            await log_event(message.guild, "Auto-Mod", f"{member.mention} in {message.channel.mention}: {violation}")
        except discord.HTTPException:
            pass


@bot.event
async def on_message(message):
    await evaluate_message(message)
    if not message.guild or message.author.bot:
        await bot.process_commands(message)
        return

    settings = await get_settings(message.guild.id)

    if as_bool(settings.get("counting_enabled", 0)) and str(message.channel.id) == str(settings.get("counting_channel_id", "")):
        state = COUNTING_STATE[message.guild.id]
        try:
            number = int(message.content.strip())
        except ValueError:
            if as_bool(settings.get("counting_reset_on_error", 0)):
                state.update(expected=1, last_user=None)
                await message.delete()
            await bot.process_commands(message)
            return
        if number != state["expected"] or state["last_user"] == message.author.id:
            if as_bool(settings.get("counting_reset_on_error", 0)):
                state.update(expected=1, last_user=None)
            await message.delete()
        else:
            state["expected"] = number + 1
            state["last_user"] = message.author.id

    if as_bool(settings.get("suggestions_enabled", 0)) and str(message.channel.id) == str(settings.get("suggestions_channel_id", "")):
        await message.add_reaction("👍")
        await message.add_reaction("👎")
        if as_bool(settings.get("suggestions_auto_thread", 1)):
            try:
                await message.create_thread(name=f"Vorschlag von {message.author.display_name}"[:100], auto_archive_duration=1440)
            except discord.HTTPException:
                pass

    if as_bool(settings.get("level_enabled", 0)):
        if str(message.channel.id) != str(settings.get("level_excluded_channel_id", "")):
            async with aiosqlite.connect(DATABASE_PATH) as db:
                await db.execute("""INSERT INTO text_xp(guild_id,user_id,xp) VALUES(?,?,?)
                    ON CONFLICT(guild_id,user_id) DO UPDATE SET xp=xp+excluded.xp""",
                    (message.guild.id, message.author.id, int(settings.get("text_xp_per_msg", 18) or 18)))
                await db.commit()
                cur = await db.execute("SELECT xp FROM text_xp WHERE guild_id=? AND user_id=?", (message.guild.id, message.author.id))
                row = await cur.fetchone()
            xp = row[0] if row else 0
            level = int((xp / 500) ** 0.5)
            channel = message.guild.get_channel(int(settings.get("level_up_channel_id") or 0))
            if level > 0 and xp in {level * level * 500}: 
                if isinstance(channel, discord.TextChannel):
                    await channel.send(f"🎉 {message.author.mention} ist jetzt Level **{level}**!")

    await bot.process_commands(message)


@bot.event
async async def on_message_edit(before, after):
    if before.content != after.content:
        await evaluate_message(after)


@bot.event
async def on_raw_reaction_add(payload):
    guild = bot.get_guild(payload.guild_id) if payload.guild_id else None
    if not guild:
        return
    settings = await get_settings(guild.id)

    if as_bool(settings.get("reaction_roles_enabled", 0)):
        try:
            mappings = json.loads(settings.get("reaction_roles", "[]"))
        except (TypeError, json.JSONDecodeError):
            mappings = []
        emoji = str(payload.emoji)
        for mapping in mappings if isinstance(mappings, list) else []:
            if isinstance(mapping, dict) and str(mapping.get("emoji")) == emoji:
                role = guild.get_role(int(mapping.get("role_id") or 0))
                member = guild.get_member(payload.user_id)
                if role and member:
                    await member.add_roles(role, reason="Nexora Reaction Role")
                break

    if as_bool(settings.get("starboard_enabled", 0)):
        channel = guild.get_channel(int(settings.get("starboard_channel_id") or 0))
        if not isinstance(channel, discord.TextChannel):
            return
        source = guild.get_channel(payload.channel_id)
        if not isinstance(source, discord.TextChannel):
            return
        try:
            message = await source.fetch_message(payload.message_id)
        except discord.HTTPException:
            return
        reaction = discord.utils.get(message.reactions, emoji=payload.emoji)
        if reaction and reaction.count >= int(settings.get("starboard_min_stars", 5) or 5):
            embed = discord.Embed(description=message.content[:4000], color=discord.Color.gold())
            embed.set_author(name=str(message.author), icon_url=message.author.display_avatar.url)
            embed.add_field(name="Quelle", value=f"[Nachricht öffnen]({message.jump_url})")
            await channel.send(embed=embed)


@bot.event
async def on_raw_reaction_remove(payload):
    guild = bot.get_guild(payload.guild_id) if payload.guild_id else None
    if not guild:
        return
    settings = await get_settings(guild.id)
    if not as_bool(settings.get("reaction_roles_enabled", 0)):
        return
    try:
        mappings = json.loads(settings.get("reaction_roles", "[]"))
    except (TypeError, json.JSONDecodeError):
        mappings = []
    emoji = str(payload.emoji)
    member = guild.get_member(payload.user_id)
    for mapping in mappings if isinstance(mappings, list) else []:
        if isinstance(mapping, dict) and str(mapping.get("emoji")) == emoji:
            role = guild.get_role(int(mapping.get("role_id") or 0))
            if role and member:
                await member.remove_roles(role, reason="Nexora Reaction Role")
            break


@bot.event
async def on_voice_state_update(member, before, after):
    settings = await get_settings(member.guild.id)
    role_id = str(settings.get("voice_role_id", ""))
    role = member.guild.get_role(int(role_id)) if role_id.isdecimal() else None
    if role:
        if after.channel and not before.channel:
            await member.add_roles(role, reason="Nexora Voice-Rolle")
        elif before.channel and not after.channel:
            await member.remove_roles(role, reason="Nexora Voice-Rolle")


@tasks.loop(minutes=1)
async def voice_xp_loop():
    for guild in bot.guilds:
        settings = await get_settings(guild.id)
        if not as_bool(settings.get("voice_xp_enabled", 0)):
            continue
        amount = int(settings.get("voice_xp_per_minute", 1) or 1)
        async with aiosqlite.connect(DATABASE_PATH) as db:
            for channel in guild.voice_channels:
                for member in channel.members:
                    if member.bot or member.voice.self_deaf or member.voice.deaf:
                        continue
                    await db.execute("""INSERT INTO voice_xp(guild_id,user_id,xp) VALUES(?,?,?)
                        ON CONFLICT(guild_id,user_id) DO UPDATE SET xp=xp+excluded.xp""",
                        (guild.id, member.id, amount))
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
        return await interaction.response.send_message("Dir fehlt die nötige Berechtigung.", ephemeral=True)
    problem = await valid_target(interaction, mitglied)
    if problem:
        return await interaction.response.send_message(problem, ephemeral=True)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("INSERT INTO warnings(guild_id,user_id,moderator_id,reason,created_at) VALUES(?,?,?,?,?)",
                               (interaction.guild_id, mitglied.id, interaction.user.id, grund, discord.utils.utcnow().isoformat()))
        await db.commit()
    await interaction.response.send_message(f"{mitglied.mention} wurde verwarnt (ID `{cur.lastrowid}`).")
    await log_event(interaction.guild, "Verwarnung", f"Mitglied: {mitglied.mention}\nGrund: {grund}\nModerator: {interaction.user.mention}")


@bot.tree.command(name="warnungen", description="Zeigt Verwarnungen eines Mitglieds.")
async def warnungen(interaction: discord.Interaction, mitglied: discord.Member):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("SELECT id,moderator_id,reason,created_at FROM warnings WHERE guild_id=? AND user_id=? ORDER BY id DESC LIMIT 10",
                               (interaction.guild_id, mitglied.id))
        rows = await cur.fetchall()
    text = "\n".join(f"#{r[0]} — {r[2]} (Moderator <@{r[1]}>, {r[3][:10]})" for r in rows) or "Keine Verwarnungen gefunden."
    await interaction.response.send_message(text[:1900], ephemeral=True)


@bot.tree.command(name="warnung_loeschen", description="Löscht eine Verwarnung anhand der ID.")
async def delete_warning(interaction: discord.Interaction, warnungs_id: int):
    if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.moderate_members:
        return await interaction.response.send_message("Dir fehlt die nötige Berechtigung.", ephemeral=True)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute("DELETE FROM warnings WHERE id=? AND guild_id=?", (warnungs_id, interaction.guild_id))
        await db.commit()
    await interaction.response.send_message("Verwarnung gelöscht." if cur.rowcount else "Verwarnungs-ID nicht gefunden.", ephemeral=True)


@bot.tree.command(name="ticket", description="Erstellt ein öffentliches Ticket-Panel.")
async def ticket_panel(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.manage_guild:
        return await interaction.response.send_message("Nur Administratoren können dieses Panel erstellen.", ephemeral=True)
    settings = await get_settings(interaction.guild_id)
    if settings.get("captcha_enabled"):
        pass
    await interaction.channel.send("**Support-Ticket**\nKlicke auf den Button, um einen privaten Support-Kanal zu öffnen.", view=TicketView())
    await interaction.response.send_message("Ticket-Panel erstellt.", ephemeral=True)


@bot.tree.command(name="verify", description="Erstellt ein Verifizierungs-Panel.")
async def verify_panel(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.manage_guild:
        return await interaction.response.send_message("Nur Administratoren dürfen dieses Panel erstellen.", ephemeral=True)
    settings = await get_settings(interaction.guild_id)
    role_id = int(settings.get("verification_role_id") or 0)
    if not role_id:
        return await interaction.response.send_message("Setze zuerst eine Verifizierungsrolle im Dashboard.", ephemeral=True)
    await interaction.channel.send("**Server-Verifizierung**", view=VerificationView(role_id))
    await interaction.response.send_message("Verifizierungs-Panel erstellt.", ephemeral=True)


@bot.tree.command(name="giveaway", description="Startet ein einfaches Giveaway.")
@app_commands.describe(dauer_stunden="Dauer in Stunden", gewinn="Gewinn")
async def giveaway(interaction: discord.Interaction, dauer_stunden: app_commands.Range[int, 1, 720], gewinn: str):
    if not interaction.user.guild_permissions.manage_guild:
        return await interaction.response.send_message("Nur Administratoren können Giveaways starten.", ephemeral=True)
    ends = discord.utils.utcnow() + timedelta(hours=dauer_stunden)
    embed = discord.Embed(title="🎉 Giveaway", description=f"Gewinn: **{gewinn}**\nReagiere mit 🎉, um teilzunehmen.", color=discord.Color.gold())
    embed.set_footer(text=f"Endet {discord.utils.format_dt(ends, 'R')}")
    await interaction.response.send_message(embed=embed)
    message = await interaction.original_response()
    await message.add_reaction("🎉")


@bot.tree.command(name="echtzeit_ban_config", description="Konfiguriert Echtzeit-Bans.")
@app_commands.default_permissions(administrator=True)
async def realtime_ban_config(interaction: discord.Interaction, links: bool = None, spam: bool = None, honeypot: bool = None, raid: bool = None):
    updates = {}
    if links is not None:
        updates["links_realtime_ban"] = int(links)
    if spam is not None:
        updates["spam_realtime_ban"] = int(spam)
    if honeypot is not None:
        updates["honeypot_realtime_ban"] = int(honeypot)
    if raid is not None:
        updates["raid_realtime_ban"] = int(raid)
    settings = await update_settings(interaction.guild_id, updates) if updates else await get_settings(interaction.guild_id)
    await interaction.response.send_message(
        "Echtzeit-Bans: " + ", ".join(f"{name}={'Ja' if as_bool(settings[key]) else 'Nein'}" for name, key in [("Links", "links_realtime_ban"), ("Spam", "spam_realtime_ban"), ("Honeypot", "honeypot_realtime_ban"), ("Raid", "raid_realtime_ban")]),
        ephemeral=True)


def run_dashboard():
    serve(dashboard_app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))), threads=8)


if __name__ == "__main__":
    Thread(target=run_dashboard, name="nexora-dashboard", daemon=True).start()
    bot.run(TOKEN)
