import asyncio
import json
import os
import sqlite3
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import aiohttp
import discord
from discord.ext import commands, tasks

# ==============================================================================
# KONFIGURATION & UMGEBUNGSVARIABLEN
# ==============================================================================
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "DEIN_DISCORD_BOT_TOKEN")
DB_PATH = os.getenv("DATABASE_PATH", "bot_realtime.db")
DASHBOARD_URL = os.getenv("DASHBOARD_URL", "http://127.0.0.1:5000").rstrip("/")
INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY", "change-me-in-production")
COMMAND_PREFIX = os.getenv("BOT_PREFIX", "!")

# ==============================================================================
# DATENBANK-HELPER (WAL-MODUS FÜR PARALLELEN ECHTZEIT-ZUGRIFF)
# ==============================================================================
def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db() -> None:
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS guild_config (
                guild_id TEXT PRIMARY KEY,
                config_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS members_state (
                guild_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                username TEXT NOT NULL,
                display_name TEXT NOT NULL,
                avatar_url TEXT,
                joined_at TEXT,
                status TEXT NOT NULL DEFAULT 'online',
                xp INTEGER NOT NULL DEFAULT 0,
                level INTEGER NOT NULL DEFAULT 1,
                warnings INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (guild_id, user_id)
            );

            CREATE TABLE IF NOT EXISTS live_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                title TEXT NOT NULL,
                detail TEXT NOT NULL,
                payload_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS moderation_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id TEXT NOT NULL,
                action TEXT NOT NULL,
                target_id TEXT NOT NULL,
                target_name TEXT NOT NULL,
                moderator_id TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ==============================================================================
# BOT-KLASSE MIT ECHTZEIT-CONFIG, ANTI-SPAM & LIVE-STREAMING
# ==============================================================================
class RealtimeBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.members = True
        intents.messages = True
        intents.message_content = True
        intents.guilds = True
        intents.presences = True
        intents.voice_states = True

        super().__init__(command_prefix=COMMAND_PREFIX, intents=intents)
        self.guild_configs: Dict[str, Dict[str, Any]] = {}
        self.user_messages: Dict[tuple, deque] = defaultdict(lambda: deque(maxlen=25))
        self.recent_joins: Dict[str, deque] = defaultdict(lambda: deque(maxlen=50))
        self.http_session: Optional[aiohttp.ClientSession] = None

    async def setup_hook(self) -> None:
        init_db()
        self.http_session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=5)
        )
        self.refresh_configs_task.start()
        self.voice_xp_task.start()

    async def close(self) -> None:
        self.refresh_configs_task.cancel()
        self.voice_xp_task.cancel()
        if self.http_session and not self.http_session.closed:
            await self.http_session.close()
        await super().close()

    def load_guild_config(self, guild_id: str) -> Dict[str, Any]:
        with get_db() as conn:
            row = conn.execute(
                "SELECT config_json FROM guild_config WHERE guild_id = ?",
                (str(guild_id),),
            ).fetchone()

        default_cfg: Dict[str, Any] = {
            "welcome_enabled": True,
            "welcome_channel_id": None,
            "welcome_message": "Willkommen {user} auf **{server}**! Du bist Mitglied #{member_count}.",
            "leave_enabled": True,
            "leave_channel_id": None,
            "leave_message": "**{user}** hat den Server verlassen.",
            "mod_log_channel_id": None,
            "autorole_id": None,
            "links_enabled": True,
            "spam_enabled": True,
            "spam_limit": 5,
            "spam_window_seconds": 6,
            "raid_enabled": True,
            "raid_join_count": 8,
            "raid_window_seconds": 10,
            "voice_xp_enabled": True,
            "voice_xp_per_minute": 10,
            "voice_role_id": None,
            "module_embeds": {},
        }

        if not row:
            with get_db() as conn:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO guild_config (guild_id, config_json, updated_at)
                    VALUES (?, ?, ?)
                    """,
                    (str(guild_id), json.dumps(default_cfg), utc_now_iso()),
                )
            self.guild_configs[str(guild_id)] = default_cfg
            return default_cfg

        try:
            parsed = json.loads(row["config_json"])
            merged = {**default_cfg, **parsed}
        except json.JSONDecodeError:
            merged = default_cfg

        self.guild_configs[str(guild_id)] = merged
        return merged

    def get_cfg(self, guild_id: int | str) -> Dict[str, Any]:
        gid = str(guild_id)
        if gid not in self.guild_configs:
            return self.load_guild_config(gid)
        return self.guild_configs[gid]

    async def emit_live_event(
        self,
        guild_id: int | str,
        event_type: str,
        title: str,
        detail: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        gid = str(guild_id)
        now_iso = utc_now_iso()
        payload_data = payload or {}

        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO live_events (guild_id, event_type, title, detail, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (gid, event_type, title, detail, json.dumps(payload_data), now_iso),
            )

        if self.http_session and not self.http_session.closed:
            try:
                async with self.http_session.post(
                    f"{DASHBOARD_URL}/api/internal/event",
                    headers={"X-Internal-Key": INTERNAL_API_KEY},
                    json={
                        "guild_id": gid,
                        "event_type": event_type,
                        "title": title,
                        "detail": detail,
                        "payload": payload_data,
                        "created_at": now_iso,
                    },
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        # Wenn das Dashboard eine frische Config mitliefert, direkt übernehmen
                        if isinstance(data.get("config"), dict):
                            self.guild_configs[gid] = {
                                **self.get_cfg(gid),
                                **data["config"],
                            }
            except Exception:
                # Dashboard kann kurzzeitig neu starten; DB bleibt Konsistenz-Quelle
                pass

    def upsert_member(self, member: discord.Member, status: Optional[str] = None) -> None:
        gid = str(member.guild.id)
        uid = str(member.id)
        effective_status = status or str(getattr(member, "status", "online"))
        joined_iso = member.joined_at.isoformat() if member.joined_at else utc_now_iso()
        avatar = member.display_avatar.url if member.display_avatar else ""

        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO members_state (
                    guild_id, user_id, username, display_name, avatar_url,
                    joined_at, status, xp, level, warnings, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, 1, 0, ?)
                ON CONFLICT(guild_id, user_id) DO UPDATE SET
                    username = excluded.username,
                    display_name = excluded.display_name,
                    avatar_url = excluded.avatar_url,
                    status = excluded.status,
                    updated_at = excluded.updated_at
                """,
                (
                    gid,
                    uid,
                    member.name,
                    member.display_name,
                    avatar,
                    joined_iso,
                    effective_status,
                    utc_now_iso(),
                ),
            )

    def add_xp(self, guild_id: int | str, user_id: int | str, amount: int) -> int:
        gid = str(guild_id)
        uid = str(user_id)
        with get_db() as conn:
            row = conn.execute(
                "SELECT xp, level FROM members_state WHERE guild_id = ? AND user_id = ?",
                (gid, uid),
            ).fetchone()
            current_xp = (row["xp"] if row else 0) + amount
            new_level = max(1, (current_xp // 100) + 1)
            conn.execute(
                """
                UPDATE members_state
                SET xp = ?, level = ?, updated_at = ?
                WHERE guild_id = ? AND user_id = ?
                """,
                (current_xp, new_level, utc_now_iso(), gid, uid),
            )
        return current_xp

    def log_moderation(
        self,
        guild_id: int | str,
        action: str,
        target_id: int | str,
        target_name: str,
        moderator_id: int | str,
        reason: str,
    ) -> None:
        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO moderation_logs (
                    guild_id, action, target_id, target_name, moderator_id, reason, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(guild_id),
                    action,
                    str(target_id),
                    target_name,
                    str(moderator_id),
                    reason,
                    utc_now_iso(),
                ),
            )
            if action == "warn":
                conn.execute(
                    """
                    UPDATE members_state
                    SET warnings = warnings + 1, updated_at = ?
                    WHERE guild_id = ? AND user_id = ?
                    """,
                    (utc_now_iso(), str(guild_id), str(target_id)),
                )

    async def send_mod_log(self, guild: discord.Guild, title: str, description: str) -> None:
        cfg = self.get_cfg(guild.id)
        ch_id = cfg.get("mod_log_channel_id")
        if not ch_id:
            return
        channel = guild.get_channel(int(ch_id))
        if isinstance(channel, discord.TextChannel):
            embed = discord.Embed(
                title=title,
                description=description,
                color=discord.Color.orange(),
                timestamp=datetime.now(timezone.utc),
            )
            await channel.send(embed=embed)

    # --------------------------------------------------------------------------
    # BACKGROUND TASKS FÜR ECHTZEIT-SYNCHRONISATION
    # --------------------------------------------------------------------------
    @tasks.loop(seconds=3)
    async def refresh_configs_task(self) -> None:
        for guild in self.guilds:
            self.load_guild_config(str(guild.id))

    @refresh_configs_task.before_loop
    async def before_refresh_configs(self) -> None:
        await self.wait_until_ready()

    @tasks.loop(minutes=1)
    async def voice_xp_task(self) -> None:
        for guild in self.guilds:
            cfg = self.get_cfg(guild.id)
            if not cfg.get("voice_xp_enabled"):
                continue
            xp_gain = int(cfg.get("voice_xp_per_minute", 10))
            voice_role_id = cfg.get("voice_role_id")
            voice_role = guild.get_role(int(voice_role_id)) if voice_role_id else None

            for vc in guild.voice_channels:
                for member in vc.members:
                    if member.bot:
                        continue
                    self.upsert_member(member)
                    new_xp = self.add_xp(guild.id, member.id, xp_gain)
                    if voice_role and voice_role not in member.roles:
                        try:
                            await member.add_roles(voice_role, reason="Voice XP Aktivität")
                        except discord.Forbidden:
                            pass
                    await self.emit_live_event(
                        guild.id,
                        "xp_gain",
                        f"Voice-XP für {member.display_name}",
                        f"+{xp_gain} XP in #{vc.name} (Gesamt: {new_xp} XP)",
                        {"user_id": str(member.id), "xp": new_xp},
                    )

    @voice_xp_task.before_loop
    async def before_voice_xp(self) -> None:
        await self.wait_until_ready()

    # --------------------------------------------------------------------------
    # DISCORD EVENTS
    # --------------------------------------------------------------------------
    async def on_ready(self) -> None:
        print(f"[BOT ONLINE] Eingeloggt als {self.user} ({self.user.id})")
        for guild in self.guilds:
            self.load_guild_config(str(guild.id))
            for member in guild.members:
                if not member.bot:
                    self.upsert_member(member)
            await self.emit_live_event(
                guild.id,
                "bot_ready",
                "Bot verbunden",
                f"{self.user} ist auf {guild.name} ({guild.member_count} Mitglieder) online.",
                {"member_count": guild.member_count},
            )

    async def on_member_join(self, member: discord.Member) -> None:
        if member.bot:
            return
        guild = member.guild
        cfg = self.get_cfg(guild.id)
        now = time.monotonic()

        self.upsert_member(member, status="online")

        # Anti-Raid Prüfung
        if cfg.get("raid_enabled"):
            dq = self.recent_joins[str(guild.id)]
            dq.append(now)
            window = float(cfg.get("raid_window_seconds", 10))
            threshold = int(cfg.get("raid_join_count", 8))
            recent = [t for t in dq if now - t <= window]
            if len(recent) >= threshold:
                await self.emit_live_event(
                    guild.id,
                    "anti_raid",
                    "Anti-Raid Alarm!",
                    f"{len(recent)} Joins innerhalb von {window}s auf {guild.name}.",
                    {"joins": len(recent), "window": window},
                )
                await self.send_mod_log(
                    guild,
                    "🚨 Anti-Raid Trigger",
                    f"**{len(recent)}** Beitritte in **{window}s** erkannt.",
                )

        # Auto-Role
        autorole_id = cfg.get("autorole_id")
        if autorole_id:
            role = guild.get_role(int(autorole_id))
            if role:
                try:
                    await member.add_roles(role, reason="Dashboard Auto-Role")
                except discord.Forbidden:
                    pass

        # Welcome-Nachricht
        if cfg.get("welcome_enabled") and cfg.get("welcome_channel_id"):
            channel = guild.get_channel(int(cfg["welcome_channel_id"]))
            if isinstance(channel, discord.TextChannel):
                template = cfg.get(
                    "welcome_message",
                    "Willkommen {user} auf **{server}**!",
                )
                text = template.format(
                    user=member.mention,
                    username=member.name,
                    server=guild.name,
                    member_count=guild.member_count,
                )
                await channel.send(text)

        await self.emit_live_event(
            guild.id,
            "member_join",
            f"Beitritt: {member.display_name}",
            f"{member} ({member.id}) ist {guild.name} beigetreten.",
            {
                "user_id": str(member.id),
                "username": member.name,
                "member_count": guild.member_count,
            },
        )

    async def on_member_remove(self, member: discord.Member) -> None:
        if member.bot:
            return
        guild = member.guild
        cfg = self.get_cfg(guild.id)

        with get_db() as conn:
            conn.execute(
                "UPDATE members_state SET status = 'offline', updated_at = ? WHERE guild_id = ? AND user_id = ?",
                (utc_now_iso(), str(guild.id), str(member.id)),
            )

        if cfg.get("leave_enabled") and cfg.get("leave_channel_id"):
            channel = guild.get_channel(int(cfg["leave_channel_id"]))
            if isinstance(channel, discord.TextChannel):
                template = cfg.get("leave_message", "**{user}** hat den Server verlassen.")
                text = template.format(
                    user=member.display_name,
                    username=member.name,
                    server=guild.name,
                    member_count=guild.member_count,
                )
                await channel.send(text)

        await self.emit_live_event(
            guild.id,
            "member_leave",
            f"Verlassen: {member.display_name}",
            f"{member} ({member.id}) hat {guild.name} verlassen.",
            {
                "user_id": str(member.id),
                "username": member.name,
                "member_count": guild.member_count,
            },
        )

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or not message.guild:
            return

        guild = message.guild
        author = message.author
        cfg = self.get_cfg(guild.id)
        now = time.monotonic()

        if isinstance(author, discord.Member):
            self.upsert_member(author)

        # Link-Filter
        if cfg.get("links_enabled") and not author.guild_permissions.manage_messages:
            lowered = message.content.lower()
            if "http://" in lowered or "https://" in lowered or "discord.gg/" in lowered:
                try:
                    await message.delete()
                    await message.channel.send(
                        f"{author.mention}, Links sind hier aktuell blockiert.",
                        delete_after=5,
                    )
                    await self.emit_live_event(
                        guild.id,
                        "link_blocked",
                        "Link blockiert",
                        f"Nachricht von {author} in #{message.channel.name} gelöscht.",
                        {"user_id": str(author.id), "channel_id": str(message.channel.id)},
                    )
                    return
                except discord.Forbidden:
                    pass

        # Anti-Spam
        if cfg.get("spam_enabled") and not author.guild_permissions.manage_messages:
            key = (str(guild.id), str(author.id))
            dq = self.user_messages[key]
            dq.append(now)
            window = float(cfg.get("spam_window_seconds", 6))
            limit = int(cfg.get("spam_limit", 5))
            recent = [t for t in dq if now - t <= window]
            if len(recent) >= limit:
                dq.clear()
                try:
                    await message.channel.purge(limit=min(limit, 10), check=lambda m: m.author.id == author.id)
                    await message.channel.send(
                        f"{author.mention}, bitte kein Spam!",
                        delete_after=5,
                    )
                except discord.Forbidden:
                    pass
                self.log_moderation(
                    guild.id,
                    "spam_block",
                    author.id,
                    str(author),
                    self.user.id if self.user else 0,
                    f"Spam ({len(recent)} Nachrichten in {window}s)",
                )
                await self.emit_live_event(
                    guild.id,
                    "spam_detected",
                    f"Spam erkannt: {author.display_name}",
                    f"{len(recent)} Nachrichten in {window}s in #{message.channel.name}.",
                    {"user_id": str(author.id)},
                )
                await self.send_mod_log(
                    guild,
                    "🛡️ Anti-Spam",
                    f"**{author}** ({author.id}) hat in {message.channel.mention} gespammt.",
                )
                return

        # Chat-XP (+5 XP pro Nachricht)
        new_xp = self.add_xp(guild.id, author.id, 5)
        if new_xp % 50 == 0:
            await self.emit_live_event(
                guild.id,
                "chat_xp",
                f"XP-Meilenstein: {author.display_name}",
                f"{author.display_name} hat jetzt {new_xp} XP.",
                {"user_id": str(author.id), "xp": new_xp},
            )

        await self.process_commands(message)


# ==============================================================================
# MODERATIONS-BEFEHLE
# ==============================================================================
bot = RealtimeBot()


@bot.command(name="warn")
@commands.has_permissions(moderate_members=True)
async def warn_cmd(ctx: commands.Context, member: discord.Member, *, reason: str = "Kein Grund angegeben") -> None:
    if not ctx.guild:
        return
    bot.upsert_member(member)
    bot.log_moderation(ctx.guild.id, "warn", member.id, str(member), ctx.author.id, reason)
    await bot.emit_live_event(
        ctx.guild.id,
        "moderation_warn",
        f"Verwarnung: {member.display_name}",
        f"Von {ctx.author.display_name} verwarnt: {reason}",
        {"user_id": str(member.id), "reason": reason},
    )
    await bot.send_mod_log(
        ctx.guild,
        "⚠️ Verwarnung",
        f"**Nutzer:** {member.mention} (`{member.id}`)\n**Moderator:** {ctx.author.mention}\n**Grund:** {reason}",
    )
    await ctx.send(f"✅ {member.mention} wurde verwarnt. Grund: *{reason}*")


@bot.command(name="sync")
@commands.has_permissions(administrator=True)
async def sync_cmd(ctx: commands.Context) -> None:
    if not ctx.guild:
        return
    cfg = bot.load_guild_config(str(ctx.guild.id))
    await bot.emit_live_event(
        ctx.guild.id,
        "config_synced",
        "Konfiguration synchronisiert",
        f"{len(cfg)} Konfigurationsschlüssel neu geladen.",
        {"keys": list(cfg.keys())},
    )
    await ctx.send("🔄 Dashboard-Konfiguration wurde sofort neu geladen.")


if __name__ == "__main__":
    if DISCORD_TOKEN == "DEIN_DISCORD_BOT_TOKEN":
        raise RuntimeError("Bitte DISCORD_TOKEN als Umgebungsvariable setzen.")
    bot.run(DISCORD_TOKEN)
