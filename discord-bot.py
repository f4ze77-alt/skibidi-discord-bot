import os
import random
import string
import logging
from datetime import datetime, timezone

import asyncpg
import discord
from discord import app_commands
from discord.ext import commands

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("rp-bot")

TOKEN = os.environ.get("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("Brak zmiennej środowiskowej DISCORD_TOKEN")
intents = discord.Intents.default()

bot = commands.Bot(command_prefix="!", intents=intents)

db_pool: asyncpg.Pool | None = None


async def init_db() -> None:
    global db_pool
    db_url = os.environ.get("DATABASE_URL", "")
    db_pool = await asyncpg.create_pool(dsn=db_url, min_size=1, max_size=5)
    log.info("Połączono z bazą danych.")


def _row_to_card(row) -> dict | None:
    if row is None:
        return None
    return {
        "owner_id": row["owner_id"],
        "id_number": row["id_number"],
        "full_name": row["full_name"],
        "birth_date": row["birth_date"],
        "citizenship": row["citizenship"],
        "character": row["character"],
        "roblox_nick": row["roblox_nick"],
        "roblox_id": row["roblox_id"],
        "issued_at": row["issued_at"].isoformat() if hasattr(row["issued_at"], "isoformat") else str(row["issued_at"]),
    }


def _row_to_license(row) -> dict | None:
    if row is None:
        return None
    return {
        "owner_id": row["owner_id"],
        "license_number": row["license_number"],
        "full_name": row["full_name"],
        "birth_date": row["birth_date"],
        "categories": row["categories"],
        "roblox_id": row["roblox_id"],
        "status": row["status"],
        "issued_at": row["issued_at"].isoformat() if hasattr(row["issued_at"], "isoformat") else str(row["issued_at"]),
    }


def _row_to_car(row) -> dict | None:
    if row is None:
        return None
    return {
        "plate": row["plate"],
        "full_name": row["full_name"],
        "brand": row["brand"],
        "owner_id": row["owner_id"],
        "registered_at": row["registered_at"].isoformat() if hasattr(row["registered_at"], "isoformat") else str(row["registered_at"]),
    }


async def db_get_card(owner_id: int) -> dict | None:
    assert db_pool
    row = await db_pool.fetchrow("SELECT * FROM rp_identity_cards WHERE owner_id = $1", owner_id)
    return _row_to_card(row)


async def db_save_card(card: dict) -> None:
    assert db_pool
    await db_pool.execute(
        """
        INSERT INTO rp_identity_cards (owner_id, id_number, full_name, birth_date, citizenship, character, roblox_nick, roblox_id, issued_at)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
        ON CONFLICT (owner_id) DO UPDATE SET
            id_number = EXCLUDED.id_number,
            full_name = EXCLUDED.full_name,
            birth_date = EXCLUDED.birth_date,
            citizenship = EXCLUDED.citizenship,
            character = EXCLUDED.character,
            roblox_nick = EXCLUDED.roblox_nick,
            roblox_id = EXCLUDED.roblox_id,
            issued_at = EXCLUDED.issued_at
        """,
        card["owner_id"], card["id_number"], card["full_name"], card["birth_date"],
        card["citizenship"], card["character"], card["roblox_nick"], card["roblox_id"],
        datetime.fromisoformat(card["issued_at"]),
    )


async def db_delete_card(owner_id: int) -> dict | None:
    assert db_pool
    row = await db_pool.fetchrow("DELETE FROM rp_identity_cards WHERE owner_id = $1 RETURNING *", owner_id)
    return _row_to_card(row)


async def db_list_cards() -> list[dict]:
    assert db_pool
    rows = await db_pool.fetch("SELECT * FROM rp_identity_cards ORDER BY full_name")
    return [_row_to_card(r) for r in rows]


async def db_get_license(owner_id: int) -> dict | None:
    assert db_pool
    row = await db_pool.fetchrow("SELECT * FROM rp_driver_licenses WHERE owner_id = $1", owner_id)
    return _row_to_license(row)


async def db_save_license(lic: dict) -> None:
    assert db_pool
    await db_pool.execute(
        """
        INSERT INTO rp_driver_licenses (owner_id, license_number, full_name, birth_date, categories, roblox_id, status, issued_at)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        ON CONFLICT (owner_id) DO UPDATE SET
            license_number = EXCLUDED.license_number,
            full_name = EXCLUDED.full_name,
            birth_date = EXCLUDED.birth_date,
            categories = EXCLUDED.categories,
            roblox_id = EXCLUDED.roblox_id,
            status = EXCLUDED.status,
            issued_at = EXCLUDED.issued_at
        """,
        lic["owner_id"], lic["license_number"], lic["full_name"], lic["birth_date"],
        lic["categories"], lic["roblox_id"], lic["status"],
        datetime.fromisoformat(lic["issued_at"]),
    )


async def db_update_license_status(owner_id: int, status: str) -> None:
    assert db_pool
    await db_pool.execute("UPDATE rp_driver_licenses SET status = $1 WHERE owner_id = $2", status, owner_id)


async def db_delete_license(owner_id: int) -> dict | None:
    assert db_pool
    row = await db_pool.fetchrow("DELETE FROM rp_driver_licenses WHERE owner_id = $1 RETURNING *", owner_id)
    return _row_to_license(row)


async def db_list_licenses() -> list[dict]:
    assert db_pool
    rows = await db_pool.fetch("SELECT * FROM rp_driver_licenses ORDER BY full_name")
    return [_row_to_license(r) for r in rows]


async def db_get_car(plate: str) -> dict | None:
    assert db_pool
    row = await db_pool.fetchrow("SELECT * FROM rp_registered_cars WHERE plate = $1", plate)
    return _row_to_car(row)


async def db_save_car(car: dict) -> None:
    assert db_pool
    await db_pool.execute(
        """
        INSERT INTO rp_registered_cars (plate, full_name, brand, owner_id, registered_at)
        VALUES ($1, $2, $3, $4, $5)
        """,
        car["plate"], car["full_name"], car["brand"], car["owner_id"],
        datetime.fromisoformat(car["registered_at"]),
    )


async def db_delete_car(plate: str) -> dict | None:
    assert db_pool
    row = await db_pool.fetchrow("DELETE FROM rp_registered_cars WHERE plate = $1 RETURNING *", plate)
    return _row_to_car(row)


async def db_list_cars() -> list[dict]:
    assert db_pool
    rows = await db_pool.fetch("SELECT * FROM rp_registered_cars ORDER BY plate")
    return [_row_to_car(r) for r in rows]

ID_ALPHABET = string.ascii_uppercase + string.digits

DOCUMENTS_ROLE_NAME = "Dokumenty Access"
POLICE_ROLE_NAME = "Police Access"
REVIEW_CHANNEL_NAME = "dowody-do-akceptacji"
LICENSE_REVIEW_CHANNEL_NAME = "prawojazdy-do-akceptacji"
LICENSE_LOG_CHANNEL_NAME = "prawojazdy-logi"
CAR_LOG_CHANNEL_NAME = "samochody-logi"
LICENSE_ROLE_NAME = "Prawo Jazdy"
CHARACTER_ROLE_NAMES: dict[str, str] = {
    "1": "Dowód",
    "2": "Postac 2",
}


async def ensure_documents_role(guild: discord.Guild) -> discord.Role | None:
    """Make sure the admin role for document access exists on the guild."""
    role = discord.utils.get(guild.roles, name=DOCUMENTS_ROLE_NAME)
    if role:
        return role
    try:
        role = await guild.create_role(
            name=DOCUMENTS_ROLE_NAME,
            reason="Rola administracyjna dla dostępu do dokumentów RP",
            color=discord.Color.from_rgb(191, 97, 106),
            mentionable=True,
        )
        log.info("Stworzono rolę '%s' na serwerze %s.", DOCUMENTS_ROLE_NAME, guild.name)
        return role
    except discord.Forbidden:
        log.warning(
            "Brak uprawnień do stworzenia roli '%s' na serwerze %s. Nadaj botowi uprawnienie 'Zarządzaj rolami'.",
            DOCUMENTS_ROLE_NAME,
            guild.name,
        )
        return None
    except Exception as e:
        log.exception("Nie udało się stworzyć roli na serwerze %s: %s", guild.name, e)
        return None


def has_documents_access(member: discord.abc.User) -> bool:
    if not isinstance(member, discord.Member):
        return False
    if member.guild_permissions.administrator:
        return True
    return any(r.name == DOCUMENTS_ROLE_NAME for r in member.roles)


def has_police_access(member: discord.abc.User) -> bool:
    if not isinstance(member, discord.Member):
        return False
    if member.guild_permissions.administrator:
        return True
    return any(r.name in (DOCUMENTS_ROLE_NAME, POLICE_ROLE_NAME) for r in member.roles)


async def require_documents_access(interaction: discord.Interaction) -> bool:
    if interaction.guild is None or not isinstance(interaction.user, discord.Member):
        await interaction.response.send_message(
            "Tej komendy można używać tylko na serwerze.",
            ephemeral=True,
        )
        return False
    if not has_documents_access(interaction.user):
        await interaction.response.send_message(
            f"Nie masz uprawnień do tej komendy. Wymagana rola: **{DOCUMENTS_ROLE_NAME}** (lub Administrator serwera).",
            ephemeral=True,
        )
        return False
    return True


async def require_police_access(interaction: discord.Interaction) -> bool:
    if interaction.guild is None or not isinstance(interaction.user, discord.Member):
        await interaction.response.send_message(
            "Tej komendy można używać tylko na serwerze.",
            ephemeral=True,
        )
        return False
    if not has_police_access(interaction.user):
        await interaction.response.send_message(
            f"Nie masz uprawnień do tej komendy. Wymagana rola: **{DOCUMENTS_ROLE_NAME}** lub **{POLICE_ROLE_NAME}** (lub Administrator serwera).",
            ephemeral=True,
        )
        return False
    return True


async def _ensure_named_role(guild: discord.Guild, name: str, reason: str) -> discord.Role | None:
    role = discord.utils.get(guild.roles, name=name)
    if role:
        return role
    try:
        role = await guild.create_role(name=name, reason=reason, mentionable=True)
        log.info("Stworzono rolę '%s' na serwerze %s.", name, guild.name)
        return role
    except discord.Forbidden:
        log.warning(
            "Brak uprawnień do stworzenia roli '%s' na serwerze %s.", name, guild.name
        )
        return None
    except Exception as e:
        log.exception("Nie udało się stworzyć roli '%s' na serwerze %s: %s", name, guild.name, e)
        return None


async def ensure_character_role(guild: discord.Guild, character: str) -> discord.Role | None:
    """Make sure the role for the given character (1 or 2) exists on the guild."""
    name = CHARACTER_ROLE_NAMES.get(character)
    if not name:
        return None
    return await _ensure_named_role(guild, name, f"Rola RP dla postaci {character}")


async def ensure_license_role(guild: discord.Guild) -> discord.Role | None:
    return await _ensure_named_role(guild, LICENSE_ROLE_NAME, "Rola dla posiadaczy prawa jazdy RP")


async def ensure_police_role(guild: discord.Guild) -> discord.Role | None:
    return await _ensure_named_role(guild, POLICE_ROLE_NAME, "Rola dostępu policji do komend RP")


async def _ensure_named_channel(
    guild: discord.Guild, name: str, topic: str, reason: str
) -> discord.TextChannel | None:
    existing = discord.utils.get(guild.text_channels, name=name)
    if existing:
        return existing

    role = await ensure_documents_role(guild)
    me = guild.me
    overwrites: dict = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
    }
    if me is not None:
        overwrites[me] = discord.PermissionOverwrite(
            view_channel=True, send_messages=True, embed_links=True, read_message_history=True
        )
    if role is not None:
        overwrites[role] = discord.PermissionOverwrite(
            view_channel=True, send_messages=False, read_message_history=True
        )

    try:
        channel = await guild.create_text_channel(
            name=name, overwrites=overwrites, reason=reason, topic=topic
        )
        log.info("Stworzono kanał '#%s' na serwerze %s.", name, guild.name)
        return channel
    except discord.Forbidden:
        log.warning(
            "Brak uprawnień do stworzenia kanału '#%s' na serwerze %s. Nadaj botowi 'Zarządzaj kanałami'.",
            name, guild.name,
        )
        return None
    except Exception as e:
        log.exception("Nie udało się stworzyć kanału '#%s' na serwerze %s: %s", name, guild.name, e)
        return None


async def ensure_review_channel(guild: discord.Guild) -> discord.TextChannel | None:
    return await _ensure_named_channel(
        guild,
        REVIEW_CHANNEL_NAME,
        "Dowody tożsamości RP wysłane do akceptacji przez administrację.",
        "Kanał do akceptacji/odrzucania dowodów RP",
    )


async def ensure_license_review_channel(guild: discord.Guild) -> discord.TextChannel | None:
    return await _ensure_named_channel(
        guild,
        LICENSE_REVIEW_CHANNEL_NAME,
        "Wnioski o prawo jazdy RP do akceptacji przez administrację.",
        "Kanał do akceptacji/odrzucania praw jazdy RP",
    )


async def _ensure_police_log_channel(
    guild: discord.Guild, name: str, topic: str, reason: str
) -> discord.TextChannel | None:
    existing = discord.utils.get(guild.text_channels, name=name)
    if existing:
        return existing

    docs_role = await ensure_documents_role(guild)
    police_role = await ensure_police_role(guild)
    me = guild.me
    overwrites: dict = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
    }
    if me is not None:
        overwrites[me] = discord.PermissionOverwrite(
            view_channel=True, send_messages=True, embed_links=True, read_message_history=True
        )
    for role in (docs_role, police_role):
        if role is not None:
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True, send_messages=False, read_message_history=True
            )

    try:
        channel = await guild.create_text_channel(
            name=name, overwrites=overwrites, reason=reason, topic=topic
        )
        log.info("Stworzono kanał '#%s' na serwerze %s.", name, guild.name)
        return channel
    except discord.Forbidden:
        log.warning(
            "Brak uprawnień do stworzenia kanału '#%s' na serwerze %s.", name, guild.name
        )
        return None
    except Exception as e:
        log.exception("Nie udało się stworzyć kanału '#%s' na serwerze %s: %s", name, guild.name, e)
        return None


async def ensure_license_log_channel(guild: discord.Guild) -> discord.TextChannel | None:
    return await _ensure_police_log_channel(
        guild,
        LICENSE_LOG_CHANNEL_NAME,
        "Logi zmian statusów praw jazdy RP — kto, kiedy, jaka zmiana.",
        "Kanał logów zmian statusów praw jazdy RP",
    )


async def ensure_car_log_channel(guild: discord.Guild) -> discord.TextChannel | None:
    return await _ensure_police_log_channel(
        guild,
        CAR_LOG_CHANNEL_NAME,
        "Logi rejestracji, wyszukiwań i wyrejestrowań samochodów RP.",
        "Kanał logów samochodów RP",
    )


def generate_rp_id() -> str:
    """Generuje losowy numer dowodu RP, np. RP-AB12-CD34."""
    block1 = "".join(random.choices(ID_ALPHABET, k=4))
    block2 = "".join(random.choices(ID_ALPHABET, k=4))
    return f"RP-{block1}-{block2}"


def generate_license_id() -> str:
    """Generuje losowy numer prawa jazdy, np. PJ-AB12-CD34."""
    block1 = "".join(random.choices(ID_ALPHABET, k=4))
    block2 = "".join(random.choices(ID_ALPHABET, k=4))
    return f"PJ-{block1}-{block2}"


def build_card_embed(card: dict, member: discord.abc.User) -> discord.Embed:
    embed = discord.Embed(
        title=f"Dowód tożsamości — {card['full_name']}",
        description=f"Oficjalny dowód tożsamości RP dla {member.mention}.",
        color=discord.Color.from_rgb(94, 129, 172),
        timestamp=datetime.fromisoformat(card["issued_at"]),
    )
    embed.set_author(name=member.display_name, icon_url=member.display_avatar.url)
    embed.set_thumbnail(url=member.display_avatar.url)

    embed.add_field(name="Numer dowodu", value=f"`{card['id_number']}`", inline=True)
    embed.add_field(name="Data urodzenia", value=card["birth_date"], inline=True)
    embed.add_field(name="Obywatelstwo", value=card["citizenship"], inline=True)

    embed.add_field(name="Postać", value=card["character"], inline=True)
    embed.add_field(name="Nick Roblox", value=card["roblox_nick"], inline=True)
    embed.add_field(name="Roblox ID", value=f"`{card['roblox_id']}`", inline=True)

    embed.set_footer(text=f"Wydano • ID właściciela {member.id}")
    return embed


@bot.tree.command(name="dowod", description="[Admin] Wystaw dowód tożsamości RP dla gracza.")
@app_commands.describe(
    gracz="Gracz, dla którego wystawiasz dowód",
    imie_nazwisko="Imię i nazwisko postaci RP",
    data_urodzenia="Data urodzenia, np. 14.05.1998",
    obywatelstwo="Obywatelstwo, np. Polskie",
    postac="Numer postaci",
    nick_roblox="Nick Roblox gracza",
    roblox_id="Roblox ID gracza (liczba)",
)
@app_commands.choices(
    postac=[
        app_commands.Choice(name="1 — Mieszkaniec", value="1"),
        app_commands.Choice(name="2 — Postac 2", value="2"),
    ]
)
async def dowod(
    interaction: discord.Interaction,
    gracz: discord.Member,
    imie_nazwisko: str,
    data_urodzenia: str,
    obywatelstwo: str,
    postac: app_commands.Choice[str],
    nick_roblox: str,
    roblox_id: str,
):
    if not await require_documents_access(interaction):
        return

    if not roblox_id.strip().isdigit():
        await interaction.response.send_message("Roblox ID musi być liczbą.", ephemeral=True)
        return

    card = {
        "id_number": generate_rp_id(),
        "full_name": imie_nazwisko.strip()[:80],
        "birth_date": data_urodzenia.strip()[:20],
        "citizenship": obywatelstwo.strip()[:80],
        "character": postac.value,
        "roblox_nick": nick_roblox.strip()[:50],
        "roblox_id": roblox_id.strip()[:20],
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "owner_id": gracz.id,
    }

    await db_save_card(card)

    role_status = ""
    if interaction.guild is not None:
        role = await ensure_character_role(interaction.guild, postac.value)
        if role is not None:
            try:
                await gracz.add_roles(role, reason="Wystawiony dowód RP przez admina")
                role_status = f"\nNadana rola: {role.mention}"
            except discord.Forbidden:
                role_status = f"\n⚠️ Nie udało się nadać roli **{role.name}** (brak uprawnień)."

    embed = build_card_embed(card, gracz)
    embed.description = (
        f"Dowód wystawiony przez {interaction.user.mention} dla {gracz.mention}." + role_status
    )

    try:
        await gracz.send(
            content="📄 Administracja serwera wystawiła Twój **dowód tożsamości RP**:",
            embed=embed,
        )
        dm_info = "Dowód wysłany graczowi na PV."
    except discord.Forbidden:
        dm_info = "⚠️ Gracz ma wyłączone PV — dowód zapisany w systemie, ale nie wysłano wiadomości."

    await interaction.response.send_message(
        f"✅ Wystawiono dowód `{card['id_number']}` dla {gracz.mention}.\n{dm_info}",
        embed=embed,
        ephemeral=True,
    )


def build_license_embed(lic: dict, member: discord.abc.User) -> discord.Embed:
    embed = discord.Embed(
        title=f"Prawo jazdy — {lic['full_name']}",
        description=f"Oficjalne prawo jazdy RP dla {member.mention}.",
        color=discord.Color.from_rgb(208, 135, 112),
        timestamp=datetime.fromisoformat(lic["issued_at"]),
    )
    embed.set_author(name=member.display_name, icon_url=member.display_avatar.url)
    embed.set_thumbnail(url=member.display_avatar.url)

    embed.add_field(name="Numer prawa jazdy", value=f"`{lic['license_number']}`", inline=True)
    embed.add_field(name="Data urodzenia", value=lic["birth_date"], inline=True)
    embed.add_field(name="Kategorie", value=lic["categories"], inline=True)

    embed.add_field(name="Roblox ID", value=f"`{lic['roblox_id']}`", inline=True)
    embed.add_field(name="Status", value=lic.get("status", "Ważne"), inline=True)

    embed.set_footer(text=f"Wydano • ID właściciela {member.id}")
    return embed


LICENSE_STATUSES = ["Ważne", "Zawieszone", "Cofnięte", "Zatrzymane"]


@bot.tree.command(name="prawojazdy", description="[Admin] Wystaw prawo jazdy RP dla gracza.")
@app_commands.describe(
    gracz="Gracz, dla którego wystawiasz prawo jazdy",
    imie_nazwisko="Imię i nazwisko postaci RP",
    data_urodzenia="Data urodzenia, np. 14.05.1998",
    kategorie="Kategorie, np. B, B+E, C, D",
    roblox_id="Roblox ID gracza (liczba)",
)
async def prawojazdy(
    interaction: discord.Interaction,
    gracz: discord.Member,
    imie_nazwisko: str,
    data_urodzenia: str,
    kategorie: str,
    roblox_id: str,
):
    if not await require_documents_access(interaction):
        return

    if not roblox_id.strip().isdigit():
        await interaction.response.send_message("Roblox ID musi być liczbą.", ephemeral=True)
        return

    lic = {
        "license_number": generate_license_id(),
        "full_name": imie_nazwisko.strip()[:80],
        "birth_date": data_urodzenia.strip()[:20],
        "categories": kategorie.strip().upper()[:60],
        "roblox_id": roblox_id.strip()[:20],
        "status": "Ważne",
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "owner_id": gracz.id,
    }

    await db_save_license(lic)

    role_status = ""
    if interaction.guild is not None:
        role = await ensure_license_role(interaction.guild)
        if role is not None:
            try:
                await gracz.add_roles(role, reason="Wystawione prawo jazdy RP przez admina")
                role_status = f"\nNadana rola: {role.mention}"
            except discord.Forbidden:
                role_status = f"\n⚠️ Nie udało się nadać roli **{role.name}** (brak uprawnień)."

    embed = build_license_embed(lic, gracz)
    embed.description = (
        f"Prawo jazdy wystawione przez {interaction.user.mention} dla {gracz.mention}." + role_status
    )

    try:
        await gracz.send(
            content="🪪 Administracja serwera wystawiła Twoje **prawo jazdy RP**:",
            embed=embed,
        )
        dm_info = "Prawo jazdy wysłane graczowi na PV."
    except discord.Forbidden:
        dm_info = "⚠️ Gracz ma wyłączone PV — prawo jazdy zapisane w systemie, ale nie wysłano wiadomości."

    await interaction.response.send_message(
        f"✅ Wystawiono prawo jazdy `{lic['license_number']}` dla {gracz.mention}.\n{dm_info}",
        embed=embed,
        ephemeral=True,
    )


@bot.tree.command(
    name="status_prawojazdy",
    description="[Police] Zmień status prawa jazdy użytkownika.",
)
@app_commands.describe(
    uzytkownik="Użytkownik, którego prawo jazdy chcesz zmienić.",
    status="Nowy status prawa jazdy.",
)
@app_commands.choices(
    status=[app_commands.Choice(name=s, value=s) for s in LICENSE_STATUSES]
)
async def status_prawojazdy(
    interaction: discord.Interaction,
    uzytkownik: discord.User,
    status: app_commands.Choice[str],
):
    if not await require_police_access(interaction):
        return
    lic = await db_get_license(uzytkownik.id)
    if not lic:
        await interaction.response.send_message(
            f"{uzytkownik.display_name} nie ma jeszcze prawa jazdy.",
            ephemeral=True,
        )
        return

    old_status = lic.get("status", "Ważne")
    await db_update_license_status(uzytkownik.id, status.value)
    lic["status"] = status.value

    embed = build_license_embed(lic, uzytkownik)
    embed.title = f"🔄 Zmieniono status — {lic['full_name']}"
    embed.description = (
        f"Prawo jazdy {uzytkownik.mention}: **{old_status}** → **{status.value}**\n"
        f"Zmienione przez {interaction.user.mention}."
    )

    await interaction.response.send_message(embed=embed)

    if interaction.guild is not None:
        log_channel = await ensure_license_log_channel(interaction.guild)
        if log_channel is not None:
            log_embed = discord.Embed(
                title="📝 Zmiana statusu prawa jazdy",
                color=discord.Color.from_rgb(235, 203, 139),
                timestamp=datetime.now(timezone.utc),
            )
            log_embed.add_field(name="Kto zmienił", value=interaction.user.mention, inline=True)
            log_embed.add_field(name="Komu zmienił", value=uzytkownik.mention, inline=True)
            log_embed.add_field(name="Numer prawa jazdy", value=f"`{lic['license_number']}`", inline=False)
            log_embed.add_field(name="Imię i nazwisko", value=lic.get("full_name", "—"), inline=False)
            log_embed.add_field(name="Stary status", value=f"**{old_status}**", inline=True)
            log_embed.add_field(name="Nowy status", value=f"**{status.value}**", inline=True)
            log_embed.set_footer(
                text=f"Admin ID: {interaction.user.id} • Właściciel ID: {uzytkownik.id}"
            )
            try:
                await log_channel.send(embed=log_embed)
            except Exception as e:
                log.exception("Nie udało się wysłać logu zmiany statusu: %s", e)

    try:
        await uzytkownik.send(
            f"ℹ️ Status twojego prawa jazdy RP (`{lic['license_number']}`) został zmieniony "
            f"z **{old_status}** na **{status.value}** przez Policję."
        )
    except discord.Forbidden:
        await interaction.followup.send(
            f"⚠️ Nie udało się wysłać DM do {uzytkownik.mention}.",
            ephemeral=True,
        )


@bot.tree.command(name="moje_prawojazdy", description="Pokaż swoje prawo jazdy RP.")
async def moje_prawojazdy(interaction: discord.Interaction):
    lic = await db_get_license(interaction.user.id)
    if not lic:
        await interaction.response.send_message(
            "Nie masz jeszcze prawa jazdy. Użyj `/prawojazdy`, aby je stworzyć.",
            ephemeral=True,
        )
        return
    embed = build_license_embed(lic, interaction.user)
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="zobacz_prawojazdy", description="[Admin] Zobacz prawo jazdy RP innego użytkownika.")
@app_commands.describe(uzytkownik="Użytkownik, którego prawo jazdy chcesz zobaczyć.")
async def zobacz_prawojazdy(interaction: discord.Interaction, uzytkownik: discord.User):
    if not await require_documents_access(interaction):
        return
    lic = await db_get_license(uzytkownik.id)
    if not lic:
        await interaction.response.send_message(
            f"{uzytkownik.display_name} nie ma jeszcze prawa jazdy.",
            ephemeral=True,
        )
        return
    embed = build_license_embed(lic, uzytkownik)
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="usun_prawojazdy", description="[Admin] Usuń prawo jazdy RP użytkownika.")
@app_commands.describe(uzytkownik="Użytkownik, którego prawo jazdy chcesz usunąć.")
async def usun_prawojazdy(interaction: discord.Interaction, uzytkownik: discord.User):
    if not await require_documents_access(interaction):
        return
    lic = await db_delete_license(uzytkownik.id)
    if not lic:
        await interaction.response.send_message(
            f"{uzytkownik.display_name} nie ma prawa jazdy do usunięcia.",
            ephemeral=True,
        )
        return
    await interaction.response.send_message(
        f"Usunięto prawo jazdy `{lic['license_number']}` ({lic['full_name']}) należące do {uzytkownik.mention}."
    )


@bot.tree.command(name="moj_dowod", description="Pokaż swój dowód tożsamości RP.")
async def moj_dowod(interaction: discord.Interaction):
    card = await db_get_card(interaction.user.id)
    if not card:
        await interaction.response.send_message(
            "Nie masz jeszcze dowodu tożsamości. Użyj `/dowod`, aby go stworzyć.",
            ephemeral=True,
        )
        return
    embed = build_card_embed(card, interaction.user)
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="zobacz_dowod", description="[Admin] Zobacz dowód tożsamości RP innego użytkownika.")
@app_commands.describe(uzytkownik="Użytkownik, którego dowód chcesz zobaczyć.")
async def zobacz_dowod(interaction: discord.Interaction, uzytkownik: discord.User):
    if not await require_documents_access(interaction):
        return
    card = await db_get_card(uzytkownik.id)
    if not card:
        await interaction.response.send_message(
            f"{uzytkownik.display_name} nie ma jeszcze dowodu tożsamości.",
            ephemeral=True,
        )
        return
    embed = build_card_embed(card, uzytkownik)
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="wyslij_dowod", description="[Admin] Wyślij dowód tożsamości RP użytkownika na jego PV.")
@app_commands.describe(uzytkownik="Użytkownik, któremu chcesz wysłać dowód na PV.")
async def wyslij_dowod(interaction: discord.Interaction, uzytkownik: discord.User):
    if not await require_documents_access(interaction):
        return
    card = await db_get_card(uzytkownik.id)
    if not card:
        await interaction.response.send_message(
            f"{uzytkownik.display_name} nie ma jeszcze dowodu tożsamości.",
            ephemeral=True,
        )
        return

    embed = build_card_embed(card, uzytkownik)
    try:
        await uzytkownik.send(
            content="📄 Administracja serwera przesyła Twój oficjalny dowód tożsamości RP:",
            embed=embed,
        )
        await interaction.response.send_message(
            f"✅ Dowód tożsamości **{card['full_name']}** został wysłany do {uzytkownik.mention} na PV.",
            ephemeral=True,
        )
    except discord.Forbidden:
        await interaction.response.send_message(
            f"⚠️ Nie udało się wysłać PV do {uzytkownik.mention} — użytkownik ma wyłączone wiadomości od członków serwera.",
            ephemeral=True,
        )
    except Exception as e:
        log.exception("Błąd wysyłania dowodu na PV: %s", e)
        await interaction.response.send_message(
            "❌ Wystąpił błąd podczas wysyłania wiadomości.",
            ephemeral=True,
        )


@bot.tree.command(name="wyslij_prawojazdy", description="[Admin] Wyślij prawo jazdy RP użytkownika na jego PV.")
@app_commands.describe(uzytkownik="Użytkownik, któremu chcesz wysłać prawo jazdy na PV.")
async def wyslij_prawojazdy(interaction: discord.Interaction, uzytkownik: discord.User):
    if not await require_documents_access(interaction):
        return
    lic = await db_get_license(uzytkownik.id)
    if not lic:
        await interaction.response.send_message(
            f"{uzytkownik.display_name} nie ma jeszcze prawa jazdy.",
            ephemeral=True,
        )
        return

    embed = build_license_embed(lic, uzytkownik)
    try:
        await uzytkownik.send(
            content="🪪 Administracja serwera przesyła Twoje oficjalne prawo jazdy RP:",
            embed=embed,
        )
        await interaction.response.send_message(
            f"✅ Prawo jazdy **{lic['full_name']}** zostało wysłane do {uzytkownik.mention} na PV.",
            ephemeral=True,
        )
    except discord.Forbidden:
        await interaction.response.send_message(
            f"⚠️ Nie udało się wysłać PV do {uzytkownik.mention} — użytkownik ma wyłączone wiadomości od członków serwera.",
            ephemeral=True,
        )
    except Exception as e:
        log.exception("Błąd wysyłania prawa jazdy na PV: %s", e)
        await interaction.response.send_message(
            "❌ Wystąpił błąd podczas wysyłania wiadomości.",
            ephemeral=True,
        )


@bot.tree.command(name="wyslij_dokumenty", description="[Admin] Wyślij wszystkie dokumenty RP użytkownika na jego PV (dowód, prawo jazdy, auta).")
@app_commands.describe(uzytkownik="Użytkownik, któremu chcesz wysłać dokumenty.")
async def wyslij_dokumenty(interaction: discord.Interaction, uzytkownik: discord.User):
    if not await require_documents_access(interaction):
        return

    card = await db_get_card(uzytkownik.id)
    lic = await db_get_license(uzytkownik.id)
    cars = await db_list_cars()
    owner_cars = [c for c in cars if c["owner_id"] == uzytkownik.id]

    if not card and not lic and not owner_cars:
        await interaction.response.send_message(
            f"{uzytkownik.display_name} nie ma żadnych dokumentów RP w systemie.",
            ephemeral=True,
        )
        return

    sent = []
    failed = False

    try:
        if card:
            embed = build_card_embed(card, uzytkownik)
            await uzytkownik.send(
                content="📄 Administracja serwera przesyła Twój **dowód tożsamości RP**:",
                embed=embed,
            )
            sent.append("dowód tożsamości")

        if lic:
            embed = build_license_embed(lic, uzytkownik)
            await uzytkownik.send(
                content="🪪 Administracja serwera przesyła Twoje **prawo jazdy RP**:",
                embed=embed,
            )
            sent.append("prawo jazdy")

        if owner_cars:
            cars_embed = discord.Embed(
                title=f"🚗 Zarejestrowane pojazdy RP ({len(owner_cars)})",
                color=discord.Color.from_rgb(143, 188, 187),
                timestamp=datetime.now(timezone.utc),
            )
            for car in owner_cars:
                cars_embed.add_field(
                    name=f"`{car['plate']}` — {car['brand']}",
                    value=f"Właściciel: {car['full_name']}",
                    inline=False,
                )
            await uzytkownik.send(
                content="🚗 Administracja serwera przesyła Twoje **zarejestrowane pojazdy RP**:",
                embed=cars_embed,
            )
            sent.append(f"pojazdy ({len(owner_cars)} szt.)")

    except discord.Forbidden:
        failed = True

    if failed:
        await interaction.response.send_message(
            f"⚠️ Nie udało się wysłać PV do {uzytkownik.mention} — użytkownik ma wyłączone wiadomości od członków serwera.",
            ephemeral=True,
        )
    else:
        await interaction.response.send_message(
            f"✅ Wysłano do {uzytkownik.mention} na PV: **{', '.join(sent)}**.",
            ephemeral=True,
        )


@bot.tree.command(name="usun_dowod", description="[Admin] Usuń dowód tożsamości RP użytkownika.")
@app_commands.describe(uzytkownik="Użytkownik, którego dowód chcesz usunąć.")
async def usun_dowod(interaction: discord.Interaction, uzytkownik: discord.User):
    if not await require_documents_access(interaction):
        return
    card = await db_delete_card(uzytkownik.id)
    if not card:
        await interaction.response.send_message(
            f"{uzytkownik.display_name} nie ma dowodu tożsamości do usunięcia.",
            ephemeral=True,
        )
        return
    await interaction.response.send_message(
        f"Usunięto dowód `{card['id_number']}` ({card['full_name']}) należący do {uzytkownik.mention}."
    )


def _chunk_lines(lines: list[str], max_chars: int = 1000) -> list[str]:
    chunks: list[str] = []
    current = ""
    for line in lines:
        if len(current) + len(line) + 1 > max_chars:
            if current:
                chunks.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        chunks.append(current)
    return chunks


@bot.tree.command(name="lista_dowodow", description="[Police] Pokaż listę wszystkich wydanych dowodów RP.")
async def lista_dowodow(interaction: discord.Interaction):
    if not await require_police_access(interaction):
        return

    items = await db_list_cards()
    if not items:
        await interaction.response.send_message(
            "Nie ma jeszcze żadnych wydanych dowodów.", ephemeral=True
        )
        return

    lines = [
        f"`{card['id_number']}` — **{card['full_name']}** "
        f"(post. {card.get('character', '?')}) <@{card['owner_id']}>"
        for card in items
    ]

    embed = discord.Embed(
        title=f"Lista wydanych dowodów RP ({len(items)})",
        color=discord.Color.from_rgb(94, 129, 172),
        timestamp=datetime.now(timezone.utc),
    )
    chunks = _chunk_lines(lines)
    for i, chunk in enumerate(chunks, start=1):
        name = "Dowody" if len(chunks) == 1 else f"Dowody (część {i}/{len(chunks)})"
        embed.add_field(name=name, value=chunk, inline=False)
    embed.set_footer(text=f"Zażądane przez {interaction.user.display_name}")

    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="lista_prawojazdy", description="[Police] Pokaż listę wszystkich wydanych praw jazdy RP.")
async def lista_prawojazdy(interaction: discord.Interaction):
    if not await require_police_access(interaction):
        return

    items = await db_list_licenses()
    if not items:
        await interaction.response.send_message(
            "Nie ma jeszcze żadnych wydanych praw jazdy.", ephemeral=True
        )
        return

    lines = [
        f"`{lic['license_number']}` — **{lic['full_name']}** "
        f"[{lic.get('categories', '?')}] • {lic.get('status', 'Ważne')} • <@{lic['owner_id']}>"
        for lic in items
    ]

    embed = discord.Embed(
        title=f"Lista wydanych praw jazdy RP ({len(items)})",
        color=discord.Color.from_rgb(208, 135, 112),
        timestamp=datetime.now(timezone.utc),
    )
    chunks = _chunk_lines(lines)
    for i, chunk in enumerate(chunks, start=1):
        name = "Prawa jazdy" if len(chunks) == 1 else f"Prawa jazdy (część {i}/{len(chunks)})"
        embed.add_field(name=name, value=chunk, inline=False)
    embed.set_footer(text=f"Zażądane przez {interaction.user.display_name}")

    await interaction.response.send_message(embed=embed, ephemeral=True)


def _normalize_plate(plate: str) -> str:
    return "".join(plate.upper().split())


@bot.tree.command(
    name="rejestracja_samochodu",
    description="[Admin] Zarejestruj samochód RP dla gracza.",
)
@app_commands.describe(
    gracz="Gracz, dla którego rejestrujesz samochód",
    imie_nazwisko="Imię i nazwisko właściciela (postać RP)",
    marka_samochodu="Marka i model samochodu, np. BMW M3",
    numer_rejestracyjny="Numer rejestracyjny, np. WA12345",
)
async def rejestracja_samochodu(
    interaction: discord.Interaction,
    gracz: discord.Member,
    imie_nazwisko: str,
    marka_samochodu: str,
    numer_rejestracyjny: str,
):
    if not await require_documents_access(interaction):
        return

    plate = _normalize_plate(numer_rejestracyjny)
    if not plate or len(plate) > 20:
        await interaction.response.send_message(
            "Nieprawidłowy numer rejestracyjny.", ephemeral=True
        )
        return

    existing = await db_get_car(plate)
    if existing:
        await interaction.response.send_message(
            f"❌ Numer rejestracyjny `{plate}` jest już zarejestrowany na "
            f"**{existing['full_name']}** (<@{existing['owner_id']}>).",
            ephemeral=True,
        )
        return

    car = {
        "full_name": imie_nazwisko.strip()[:80],
        "brand": marka_samochodu.strip()[:80],
        "plate": plate,
        "owner_id": gracz.id,
        "registered_at": datetime.now(timezone.utc).isoformat(),
    }
    await db_save_car(car)

    embed = discord.Embed(
        title="🚗 Samochód zarejestrowany",
        color=discord.Color.from_rgb(143, 188, 187),
        timestamp=datetime.now(timezone.utc),
    )
    embed.add_field(name="Właściciel (Discord)", value=gracz.mention, inline=False)
    embed.add_field(name="Imię i nazwisko (RP)", value=car["full_name"], inline=False)
    embed.add_field(name="Marka samochodu", value=car["brand"], inline=True)
    embed.add_field(name="Numer rejestracyjny", value=f"`{car['plate']}`", inline=True)
    embed.set_footer(text=f"Zarejestrowane przez {interaction.user.display_name} • ID właściciela {gracz.id}")

    try:
        await gracz.send(
            content="🚗 Administracja serwera zarejestrowała Twój **samochód RP**:",
            embed=embed,
        )
        dm_info = "Potwierdzenie rejestracji wysłane graczowi na PV."
    except discord.Forbidden:
        dm_info = "⚠️ Gracz ma wyłączone PV — pojazd zapisany w systemie, ale nie wysłano wiadomości."

    await interaction.response.send_message(
        f"✅ Zarejestrowano `{car['plate']}` dla {gracz.mention}.\n{dm_info}",
        embed=embed,
        ephemeral=True,
    )

    if interaction.guild is not None:
        log_channel = await ensure_car_log_channel(interaction.guild)
        if log_channel is not None:
            log_embed = discord.Embed(
                title="🆕 Rejestracja samochodu",
                color=discord.Color.from_rgb(163, 190, 140),
                timestamp=datetime.now(timezone.utc),
            )
            log_embed.add_field(name="Admin", value=interaction.user.mention, inline=True)
            log_embed.add_field(name="Właściciel", value=gracz.mention, inline=True)
            log_embed.add_field(name="Numer rejestracyjny", value=f"`{car['plate']}`", inline=True)
            log_embed.add_field(name="Marka", value=car["brand"], inline=False)
            log_embed.add_field(name="Imię i nazwisko (RP)", value=car["full_name"], inline=False)
            log_embed.set_footer(text=f"Admin ID: {interaction.user.id} • Właściciel ID: {gracz.id}")
            try:
                await log_channel.send(embed=log_embed)
            except Exception as e:
                log.exception("Nie udało się wysłać logu rejestracji samochodu: %s", e)


@bot.tree.command(
    name="lista_samochodow",
    description="[Police] Pokaż listę wszystkich zarejestrowanych samochodów RP.",
)
async def lista_samochodow(interaction: discord.Interaction):
    if not await require_police_access(interaction):
        return

    items = await db_list_cars()
    if not items:
        await interaction.response.send_message(
            "Nie ma jeszcze żadnych zarejestrowanych samochodów.", ephemeral=True
        )
        return

    lines = [
        f"`{car['plate']}` — **{car['brand']}** • {car['full_name']} • <@{car['owner_id']}>"
        for car in items
    ]

    embed = discord.Embed(
        title=f"Lista zarejestrowanych samochodów RP ({len(items)})",
        color=discord.Color.from_rgb(143, 188, 187),
        timestamp=datetime.now(timezone.utc),
    )
    chunks = _chunk_lines(lines)
    for i, chunk in enumerate(chunks, start=1):
        name = "Samochody" if len(chunks) == 1 else f"Samochody (część {i}/{len(chunks)})"
        embed.add_field(name=name, value=chunk, inline=False)
    embed.set_footer(text=f"Zażądane przez {interaction.user.display_name}")

    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(
    name="szukaj_samochod",
    description="[Police] Wyszukaj samochód po numerze rejestracyjnym i pokaż wszystkie dane.",
)
@app_commands.describe(numer_rejestracyjny="Numer rejestracyjny samochodu do wyszukania.")
async def szukaj_samochod(interaction: discord.Interaction, numer_rejestracyjny: str):
    if not await require_police_access(interaction):
        return

    plate = _normalize_plate(numer_rejestracyjny)
    car = await db_get_car(plate)
    if not car:
        await interaction.response.send_message(
            f"Nie znaleziono zarejestrowanego samochodu o numerze `{plate}`.",
            ephemeral=True,
        )
        return

    owner_id = car["owner_id"]
    try:
        owner = await bot.fetch_user(owner_id)
    except Exception:
        owner = None

    embed = discord.Embed(
        title=f"🚗 Samochód `{car['plate']}`",
        color=discord.Color.from_rgb(143, 188, 187),
        timestamp=datetime.now(timezone.utc),
    )
    embed.add_field(name="Numer rejestracyjny", value=f"`{car['plate']}`", inline=True)
    embed.add_field(name="Marka samochodu", value=car["brand"], inline=True)
    embed.add_field(name="\u200b", value="\u200b", inline=True)
    embed.add_field(name="Imię i nazwisko właściciela", value=car["full_name"], inline=False)
    embed.add_field(
        name="Właściciel (Discord)",
        value=(f"{owner.mention} (`{owner}`)" if owner is not None else f"<@{owner_id}>"),
        inline=False,
    )
    embed.add_field(name="ID właściciela", value=f"`{owner_id}`", inline=True)

    try:
        registered_dt = datetime.fromisoformat(car["registered_at"])
        embed.add_field(
            name="Data rejestracji",
            value=discord.utils.format_dt(registered_dt, style="F"),
            inline=False,
        )
    except Exception:
        embed.add_field(name="Data rejestracji", value=car.get("registered_at", "—"), inline=False)

    owner_card = await db_get_card(owner_id)
    if owner_card:
        embed.add_field(
            name="Dowód RP właściciela",
            value=f"`{owner_card['id_number']}` — {owner_card['full_name']}",
            inline=False,
        )

    owner_lic = await db_get_license(owner_id)
    if owner_lic:
        embed.add_field(
            name="Prawo jazdy właściciela",
            value=(
                f"`{owner_lic['license_number']}` — kat. {owner_lic.get('categories', '?')} "
                f"• status: **{owner_lic.get('status', 'Ważne')}**"
            ),
            inline=False,
        )

    embed.set_footer(text=f"Zażądane przez {interaction.user.display_name}")

    await interaction.response.send_message(embed=embed, ephemeral=True)

    if interaction.guild is not None:
        log_channel = await ensure_car_log_channel(interaction.guild)
        if log_channel is not None:
            log_embed = discord.Embed(
                title="🔍 Wyszukiwanie samochodu",
                color=discord.Color.from_rgb(136, 192, 208),
                timestamp=datetime.now(timezone.utc),
            )
            log_embed.add_field(name="Kto wyszukał", value=interaction.user.mention, inline=True)
            log_embed.add_field(name="Numer rejestracyjny", value=f"`{car['plate']}`", inline=True)
            log_embed.add_field(name="Marka", value=car["brand"], inline=False)
            log_embed.add_field(name="Właściciel", value=f"{car['full_name']} (<@{owner_id}>)", inline=False)
            log_embed.set_footer(text=f"Funkcjonariusz ID: {interaction.user.id}")
            try:
                await log_channel.send(embed=log_embed)
            except Exception as e:
                log.exception("Nie udało się wysłać logu wyszukiwania samochodu: %s", e)


@bot.tree.command(
    name="usun_samochod",
    description="[Police] Wyrejestruj samochód po numerze rejestracyjnym.",
)
@app_commands.describe(numer_rejestracyjny="Numer rejestracyjny samochodu do wyrejestrowania.")
async def usun_samochod(interaction: discord.Interaction, numer_rejestracyjny: str):
    if not await require_police_access(interaction):
        return

    plate = _normalize_plate(numer_rejestracyjny)
    car = await db_delete_car(plate)
    if not car:
        await interaction.response.send_message(
            f"Nie znaleziono zarejestrowanego samochodu o numerze `{plate}`.",
            ephemeral=True,
        )
        return

    await interaction.response.send_message(
        f"🗑️ Wyrejestrowano samochód `{car['plate']}` — **{car['brand']}** "
        f"({car['full_name']}, <@{car['owner_id']}>) przez {interaction.user.mention}."
    )

    if interaction.guild is not None:
        log_channel = await ensure_car_log_channel(interaction.guild)
        if log_channel is not None:
            log_embed = discord.Embed(
                title="🗑️ Wyrejestrowanie samochodu",
                color=discord.Color.from_rgb(191, 97, 106),
                timestamp=datetime.now(timezone.utc),
            )
            log_embed.add_field(name="Kto wyrejestrował", value=interaction.user.mention, inline=True)
            log_embed.add_field(name="Numer rejestracyjny", value=f"`{car['plate']}`", inline=True)
            log_embed.add_field(name="Marka", value=car["brand"], inline=False)
            log_embed.add_field(
                name="Właściciel", value=f"{car['full_name']} (<@{car['owner_id']}>)", inline=False
            )
            log_embed.set_footer(text=f"Funkcjonariusz ID: {interaction.user.id}")
            try:
                await log_channel.send(embed=log_embed)
            except Exception as e:
                log.exception("Nie udało się wysłać logu wyrejestrowania samochodu: %s", e)


@bot.tree.command(name="info", description="Wyświetl informacje o użytkowniku Discorda.")
@app_commands.describe(uzytkownik="Użytkownik do sprawdzenia. Domyślnie ty.")
async def info(interaction: discord.Interaction, uzytkownik: discord.Member | None = None):
    target = uzytkownik or interaction.user

    embed = discord.Embed(
        title=f"{target.display_name}",
        color=discord.Color.from_rgb(136, 192, 208),
        timestamp=datetime.now(timezone.utc),
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.add_field(name="Nazwa użytkownika", value=str(target), inline=True)
    embed.add_field(name="ID użytkownika", value=f"`{target.id}`", inline=True)
    embed.add_field(name="Bot?", value="Tak" if target.bot else "Nie", inline=True)

    if target.created_at:
        embed.add_field(
            name="Konto utworzone",
            value=discord.utils.format_dt(target.created_at, style="F"),
            inline=False,
        )

    if isinstance(target, discord.Member):
        if target.joined_at:
            embed.add_field(
                name="Dołączył do serwera",
                value=discord.utils.format_dt(target.joined_at, style="F"),
                inline=False,
            )
        roles = [r.mention for r in target.roles if r.name != "@everyone"]
        if roles:
            embed.add_field(
                name=f"Role ({len(roles)})",
                value=" ".join(roles[:20]),
                inline=False,
            )

    card = await db_get_card(target.id)
    if card:
        embed.add_field(
            name="Tożsamość RP",
            value=f"**{card['full_name']}** — `{card['id_number']}`",
            inline=False,
        )

    embed.set_footer(text=f"Zażądane przez {interaction.user.display_name}")
    await interaction.response.send_message(embed=embed)


async def _sync_to_all_guilds():
    total = 0
    for guild in bot.guilds:
        try:
            await ensure_documents_role(guild)
            await ensure_police_role(guild)
            await ensure_review_channel(guild)
            await ensure_license_review_channel(guild)
            await ensure_license_log_channel(guild)
            await ensure_car_log_channel(guild)
            bot.tree.copy_global_to(guild=guild)
            synced = await bot.tree.sync(guild=guild)
            total += len(synced)
            log.info("Zsynchronizowano %d komend dla serwera %s (id=%s).", len(synced), guild.name, guild.id)
        except Exception as e:
            log.exception("Nie udało się zsynchronizować komend dla serwera %s: %s", guild.id, e)
    return total


@bot.event
async def on_ready():
    log.info("Zalogowano jako %s (id=%s)", bot.user, bot.user.id if bot.user else "?")

    await init_db()

    total = await _sync_to_all_guilds()
    log.info("Łącznie zsynchronizowano %d komend per-serwer (na %d serwerach).", total, len(bot.guilds))

    try:
        bot.tree.clear_commands(guild=None)
        await bot.tree.sync()
        log.info("Wyczyszczono globalne komendy slash (zostają tylko per-serwer).")
    except Exception as e:
        log.exception("Nie udało się wyczyścić globalnych komend: %s", e)


@bot.event
async def on_guild_join(guild: discord.Guild):
    try:
        await ensure_documents_role(guild)
        await ensure_police_role(guild)
        await ensure_review_channel(guild)
        await ensure_license_review_channel(guild)
        await ensure_license_log_channel(guild)
        await ensure_car_log_channel(guild)
        bot.tree.copy_global_to(guild=guild)
        synced = await bot.tree.sync(guild=guild)
        log.info("Bot dołączył do serwera %s — zsynchronizowano %d komend.", guild.name, len(synced))
    except Exception as e:
        log.exception("Błąd synchronizacji po dołączeniu do serwera %s: %s", guild.id, e)


if __name__ == "__main__":
    bot.run(TOKEN)

