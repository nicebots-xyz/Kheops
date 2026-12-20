# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""The information message: built from the extension's texts, sent or edited, then kept up to date.

The message sent (or edited) by `/informations_send` is remembered with its sections, so it can be
rebuilt whenever its data changes: the recruiting section follows the recruitment form edited from
the dashboard (open positions and their number of openings).
"""

import io
import logging
from collections.abc import Collection
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Never, cast

import aiofile
import discord
from discord.components import MediaGalleryItem
from discord.ui import DesignerView, MediaGallery, Section, Separator, TextDisplay, Thumbnail, ViewItem

from src import custom, i18n
from src.database.models import (
    MESSAGE_TEXT_MAX_LENGTH_INFORMATIONS,
    Guild,
    InformationsMessage,
    InformationsSection,
    InformationsTexts,
    RecruitmentSettings,
)
from src.database.models.recruitment_templates import InfoTemplates

from .translations import InformationsSendCommandStrings

logger = logging.getLogger(__name__)

COG_NAME = "SendCog"
#: In `self_text`, replaced by the bot's mention.
BOT_PLACEHOLDER = "{bot}"


class MessageTooLongError(ValueError):
    """The texts of the message go over Discord's limit."""

    def __init__(self, length: int) -> None:
        super().__init__(
            f"The message is {length} characters long, over the limit of {MESSAGE_TEXT_MAX_LENGTH_INFORMATIONS}"
        )
        self.length: int = length


class RefreshResult(StrEnum):
    UPDATED = "updated"
    NOT_LINKED = "not_linked"
    CHANNEL_MISSING = "channel_missing"
    MESSAGE_MISSING = "message_missing"
    FORBIDDEN = "forbidden"
    FAILED = "failed"
    TOO_LONG = "too_long"


class SendCog(discord.Cog):
    def __init__(self, bot: custom.Bot) -> None:
        self.bot: custom.Bot = bot

    def strings(self) -> InformationsSendCommandStrings:
        """Texts of the message in the default locale, for edits made outside a command."""
        translations = cast("i18n.classes.Translatable", getattr(self.informations_send, "translations"))  # noqa: B009 - set by the i18n loader
        return cast("InformationsSendCommandStrings", cast("object", i18n.apply_locale(translations, None)))

    def default_texts(self, strings: InformationsSendCommandStrings | None = None) -> dict[str, str]:
        """Return the texts used when none is edited, keyed like `InformationsTexts`."""
        strings = strings or self.strings()
        return {
            name: str(getattr(strings, name)).replace("{bot.user.mention}", BOT_PLACEHOLDER)
            for name in InformationsTexts.model_fields
        }

    def texts(self, edited: InformationsTexts, strings: InformationsSendCommandStrings | None = None) -> dict[str, str]:
        """Return the texts to show: the edited ones, the defaults for the others, `{bot}` filled in."""
        mention = self.bot.user.mention if self.bot.user is not None else ""
        overrides = {name: value for name, value in edited.model_dump().items() if value is not None}
        merged = {**self.default_texts(strings), **overrides}
        return {name: text.replace(BOT_PLACEHOLDER, mention) for name, text in merged.items()}

    async def get_networks_image(self) -> discord.File:
        async with aiofile.AIOFile(Path(__file__).parent / "assets" / "networks.png", "rb") as file:
            return discord.File(io.BytesIO(await file.read()), filename="networks.png")  # pyright: ignore[reportArgumentType]

    async def recruiting_text(self, guild_id: int) -> str | None:
        """Render the recruiting section from the recruitment settings, `None` to hide it."""
        settings = await RecruitmentSettings.get_or_none(guild_id=guild_id)
        templates = settings.templates.info if settings is not None else InfoTemplates()
        return templates.render(
            is_open=settings is not None and settings.is_open,
            positions=settings.form.positions if settings is not None else [],
            updated_at=discord.utils.format_dt(datetime.now(UTC), "f"),
        )

    async def edited_texts(
        self, guild_id: int, strings: InformationsSendCommandStrings | None = None
    ) -> dict[str, str]:
        """Return the texts to show for a guild: its edited texts over the defaults."""
        linked = await InformationsMessage.get_or_none(guild_id=guild_id)
        return self.texts(linked.texts if linked is not None else InformationsTexts(), strings)

    async def build_message(
        self, guild_id: int, texts: dict[str, str], sections: Collection[InformationsSection]
    ) -> tuple[list[ViewItem[DesignerView]], list[discord.File]]:
        """Build the message's components.

        Raises:
            MessageTooLongError: The texts go over Discord's limit.

        """
        blocks: list[list[ViewItem[DesignerView]]] = []
        files: list[discord.File] = []
        length = 0

        def text(content: str) -> TextDisplay[DesignerView, Never]:
            nonlocal length
            length += len(content)
            return TextDisplay[DesignerView, Never](content)

        if InformationsSection.MAIN in sections:
            blocks.append([text(texts["main_text"])])

        if InformationsSection.NETWORKS in sections:
            networks_file = await self.get_networks_image()
            files.append(networks_file)
            blocks.append(
                [
                    text(texts["networks_heading"]),
                    MediaGallery[DesignerView](MediaGalleryItem(f"attachment://{networks_file.filename}")),
                    text(texts["networks_text"]),
                ]
            )

        if InformationsSection.TIPEEE in sections:
            blocks.append([text(texts["tipeee_text"])])

        if InformationsSection.LEVEL_ROLES in sections:
            blocks.append([text(texts["leveled_roles_text"])])

        if InformationsSection.VC_ROLES in sections:
            blocks.append([text(texts["activity_roles_voice"])])

        if InformationsSection.RECRUITING in sections:
            recruiting = await self.recruiting_text(guild_id)
            if recruiting is not None:
                blocks.append([text(recruiting)])

        if InformationsSection.SELF in sections:
            blocks.append(
                [
                    Section(
                        text(texts["self_text"]),
                        accessory=Thumbnail(url=self.bot.user.avatar.url),  # pyright: ignore[reportOptionalMemberAccess]
                    )
                ]
            )

        if length > MESSAGE_TEXT_MAX_LENGTH_INFORMATIONS:
            raise MessageTooLongError(length)

        for i, block in enumerate(blocks):
            if i != len(blocks) - 1:
                block.append(Separator[DesignerView](divider=True, spacing=discord.SeparatorSpacingSize.large))

        return [item for block in blocks for item in block], files

    async def send(
        self,
        guild_id: int,
        channel: discord.abc.Messageable,
        sections: Collection[InformationsSection],
        texts: dict[str, str],
        *,
        message_id: int | None = None,
    ) -> discord.Message:
        """Send the message to a channel, or edit `message_id` there.

        Raises:
            MessageTooLongError: The texts go over Discord's limit.
            discord.HTTPException: The message could not be sent, fetched or edited.

        """
        components, files = await self.build_message(guild_id, texts, sections)
        view = DesignerView(*components)
        if message_id is None:
            return await channel.send(view=view, files=files, allowed_mentions=discord.AllowedMentions.none())
        message = await channel.fetch_message(message_id)
        return await message.edit(
            view=view, files=files, attachments=[], allowed_mentions=discord.AllowedMentions.none()
        )

    async def refresh(self, guild_id: int) -> RefreshResult:
        """Rebuild the remembered message of a guild with its current data."""
        linked = await InformationsMessage.get_or_none(guild_id=guild_id)
        if linked is None or linked.channel_id is None or linked.message_id is None:
            return RefreshResult.NOT_LINKED
        guild = self.bot.get_guild(guild_id)
        channel = guild.get_channel(linked.channel_id) if guild is not None else None
        if not isinstance(channel, discord.TextChannel):
            return RefreshResult.CHANNEL_MISSING
        sections = [InformationsSection(s) for s in linked.sections if s in InformationsSection]
        return await self._edit(guild_id, channel, sections, self.texts(linked.texts), linked.message_id)

    async def _edit(
        self,
        guild_id: int,
        channel: discord.TextChannel,
        sections: Collection[InformationsSection],
        texts: dict[str, str],
        message_id: int,
    ) -> RefreshResult:
        try:
            await self.send(guild_id, channel, sections, texts, message_id=message_id)
        except MessageTooLongError:
            return RefreshResult.TOO_LONG
        except discord.NotFound:
            return RefreshResult.MESSAGE_MISSING
        except discord.Forbidden:
            return RefreshResult.FORBIDDEN
        except discord.HTTPException:
            logger.exception("Could not update the information message of guild %s", guild_id)
            return RefreshResult.FAILED
        return RefreshResult.UPDATED

    @staticmethod
    async def get_or_create(guild_id: int) -> InformationsMessage:
        """Fetch (or create, unlinked) a guild's information message row."""
        await Guild.get_or_create(id=guild_id)
        linked, _ = await InformationsMessage.get_or_create(guild_id=guild_id)
        return linked

    @classmethod
    async def remember(
        cls, guild_id: int, channel_id: int, message_id: int, sections: Collection[InformationsSection]
    ) -> InformationsMessage:
        """Remember the message to keep up to date, replacing the previous one. Its texts are kept."""
        linked = await cls.get_or_create(guild_id)
        linked.channel_id = channel_id
        linked.message_id = message_id
        linked.sections = [s.value for s in InformationsSection if s in sections]
        await linked.save(update_fields=["channel_id", "message_id", "sections", "updated_at"])
        return linked

    @discord.slash_command(default_member_permissions=discord.Permissions(administrator=True))
    async def informations_send(  # noqa: PLR0917
        self,
        ctx: custom.ApplicationContext[InformationsSendCommandStrings],
        main: bool = True,
        networks: bool = True,
        tipeee_text: bool = True,
        level_roles: bool = True,
        vc_roles: bool = True,
        recruiting: bool = True,
        self_text: bool = True,
        message_url: str | None = None,
    ) -> None:
        if ctx.guild is None or not isinstance(ctx.channel, discord.abc.Messageable):
            return
        chosen = {
            InformationsSection.MAIN: main,
            InformationsSection.NETWORKS: networks,
            InformationsSection.TIPEEE: tipeee_text,
            InformationsSection.LEVEL_ROLES: level_roles,
            InformationsSection.VC_ROLES: vc_roles,
            InformationsSection.RECRUITING: recruiting,
            InformationsSection.SELF: self_text,
        }
        sections = [section for section, shown in chosen.items() if shown]

        texts = await self.edited_texts(ctx.guild.id, ctx.translations)
        channel: discord.abc.Messageable = ctx.channel
        message_id: int | None = None
        if message_url:
            channel_id, raw_message_id = message_url.split("/")[-2:]
            fetched = await ctx.guild.get_or_fetch(discord.TextChannel, int(channel_id))
            if fetched is None:
                return
            channel, message_id = fetched, int(raw_message_id)
        try:
            message = await self.send(ctx.guild.id, channel, sections, texts, message_id=message_id)
        except MessageTooLongError as e:
            await ctx.respond(ctx.translations.message_too_long.format(length=e.length), ephemeral=True)
            return
        await self.remember(ctx.guild.id, message.channel.id, message.id, sections)

        await ctx.respond(ctx.translations.message_sent, ephemeral=True)


def find_cog(bot: discord.Client) -> SendCog | None:
    """Return the loaded `SendCog`, `None` when the extension is not loaded."""
    cog = bot.get_cog(COG_NAME) if isinstance(bot, discord.Bot) else None
    return cog if isinstance(cog, SendCog) else None


async def refresh_informations_message(bot: discord.Client, guild_id: int) -> RefreshResult:
    """Rebuild a guild's information message, e.g. after the recruitment form changed.

    Returns:
        What happened. `NOT_LINKED` too when the `informations` extension is not loaded.

    """
    cog = find_cog(bot)
    if cog is None:
        return RefreshResult.NOT_LINKED
    return await cog.refresh(guild_id)


__all__ = (
    "BOT_PLACEHOLDER",
    "COG_NAME",
    "MessageTooLongError",
    "RefreshResult",
    "SendCog",
    "refresh_informations_message",
)
