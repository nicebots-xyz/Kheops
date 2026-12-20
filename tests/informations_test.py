# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""Tests of the information message: edited texts, recruiting section and length limit."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, cast

import pytest
from discord.ui import TextDisplay
from tortoise import Tortoise

from src.database.models import (
    Guild,
    InformationsMessage,
    InformationsSection,
    InformationsTexts,
    RecruitmentSettings,
)
from src.database.models.recruitment_form import FormPosition, RecruitmentForm
from src.extensions.informations.cog import MessageTooLongError, RefreshResult, SendCog
from src.i18n import Strings

if TYPE_CHECKING:
    from src import custom
    from src.extensions.informations.translations import InformationsSendCommandStrings

GUILD_ID = 1
MENTION = "<@42>"
DEFAULTS = {
    "main_text": "# Informations",
    "networks_heading": "## Réseaux",
    "networks_text": "liens",
    "tipeee_text": "## Tipeee",
    "leveled_roles_text": "## Niveaux",
    "activity_roles_voice": "## Vocal",
    "self_text": "Ce bot ({bot.user.mention}) est open source.",
}


@dataclass
class _FakeUser:
    mention: str = MENTION


@dataclass
class _FakeBot:
    user: _FakeUser = field(default_factory=_FakeUser)


def _strings() -> "InformationsSendCommandStrings":
    return cast("InformationsSendCommandStrings", cast("object", Strings(DEFAULTS)))


def _run(test: Callable[[SendCog], Awaitable[None]]) -> None:
    async def run() -> None:
        await Tortoise.init(db_url="sqlite://:memory:", modules={"models": ["src.database.models"]})
        await Tortoise.generate_schemas()
        try:
            await test(SendCog(cast("custom.Bot", cast("object", _FakeBot()))))
        finally:
            await Tortoise.close_connections()

    asyncio.run(run())


def _contents(items: object) -> list[str]:
    return [item.content for item in cast("list[object]", items) if isinstance(item, TextDisplay)]


def test_edited_texts_override_defaults() -> None:
    async def test(cog: SendCog) -> None:
        assert cog.default_texts(_strings())["self_text"] == "Ce bot ({bot}) est open source."
        texts = cog.texts(InformationsTexts(main_text="# Bienvenue", tipeee_text="Soutien {bot}"), _strings())
        assert texts["main_text"] == "# Bienvenue"
        assert texts["tipeee_text"] == f"Soutien {MENTION}"
        assert texts["networks_text"] == "liens"
        assert texts["self_text"] == f"Ce bot ({MENTION}) est open source."

    _run(test)


def test_recruiting_section_follows_the_form() -> None:
    async def test(cog: SendCog) -> None:
        sections = [InformationsSection.MAIN, InformationsSection.RECRUITING]
        texts = cog.texts(InformationsTexts(), _strings())

        items, files = await cog.build_message(GUILD_ID, texts, sections)
        assert not files
        assert "ne recrute pas" in _contents(items)[1]  # no settings yet: closed text

        await Guild.create(id=GUILD_ID)
        form = RecruitmentForm(positions=[FormPosition(id="mod", name="Modérateur Discord", openings=5)])
        await RecruitmentSettings.create(guild_id=GUILD_ID, is_open=True, form=form)
        items, _ = await cog.build_message(GUILD_ID, texts, sections)
        assert "- **Modérateur Discord** (5 postes)" in _contents(items)[1]

    _run(test)


def test_message_too_long_is_refused() -> None:
    async def test(cog: SendCog) -> None:
        texts = cog.texts(InformationsTexts(main_text="x" * 3000, tipeee_text="y" * 1500), _strings())
        with pytest.raises(MessageTooLongError):
            await cog.build_message(GUILD_ID, texts, [InformationsSection.MAIN, InformationsSection.TIPEEE])

    _run(test)


def test_remember_keeps_texts() -> None:
    async def test(cog: SendCog) -> None:
        assert await cog.refresh(GUILD_ID) is RefreshResult.NOT_LINKED
        linked = await SendCog.get_or_create(GUILD_ID)
        linked.texts = InformationsTexts(main_text="# Bienvenue")
        await linked.save()
        assert await cog.refresh(GUILD_ID) is RefreshResult.NOT_LINKED  # texts only, no message yet

        await SendCog.remember(GUILD_ID, 10, 20, [InformationsSection.RECRUITING, InformationsSection.MAIN])
        stored = await InformationsMessage.get(guild_id=GUILD_ID)
        assert (stored.channel_id, stored.message_id) == (10, 20)
        assert stored.sections == ["main", "recruiting"]
        assert stored.texts.main_text == "# Bienvenue"

    _run(test)
