# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""HTTP API routes for the information message, exposed to the dashboard backend.

Mounted under `/informations/v1` and protected by the shared `require_api_key` dependency. The
dashboard picks the message to keep up to date (an existing message of the bot, or a new one it
sends), the sections it shows and their texts (`{bot}`, see `BOT_PLACEHOLDER`), and can rebuild it on demand.
"""

from datetime import datetime
from typing import TYPE_CHECKING

import discord
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Response, status
from pydantic import BaseModel, Field

from src.database.models import InformationsMessage, InformationsSection, InformationsTexts
from src.extensions.dashboard_api.auth import require_api_key

from .cog import MessageTooLongError, RefreshResult, SendCog, find_cog

if TYPE_CHECKING:
    from src.startup.types import ExtensionConfig


class InformationsMessageResponse(BaseModel):
    linked: bool
    channel_id: int | None = None
    message_id: int | None = None
    sections: list[InformationsSection] = Field(default_factory=list)
    #: Texts edited from the dashboard, `null` where the default is used.
    texts: InformationsTexts = Field(default_factory=InformationsTexts)
    #: The default texts, keyed like `texts`. In `self_text`, `{bot}` is the bot's mention.
    defaults: dict[str, str] = Field(default_factory=dict)
    updated_at: datetime | None = None
    #: Outcome of the rebuild done by the request, if any.
    result: RefreshResult | None = None


class InformationsMessageRequest(BaseModel):
    channel_id: int
    #: An existing message of the bot in that channel; `None` sends a new message there.
    message_id: int | None = None
    sections: list[InformationsSection] = Field(min_length=1)


def _too_long(e: MessageTooLongError) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, {"errors": [str(e)], "length": e.length})


def setup_webserver(app: FastAPI, bot: discord.Client, config: "ExtensionConfig") -> None:  # noqa: ARG001, PLR0915 - no config used, one router whose routes are short
    router = APIRouter(prefix="/informations/v1", dependencies=[Depends(require_api_key)])

    def cog() -> SendCog:
        found = find_cog(bot)
        if found is None:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The informations extension is not loaded")
        return found

    def response(linked: InformationsMessage, result: RefreshResult | None = None) -> InformationsMessageResponse:
        return InformationsMessageResponse(
            linked=linked.message_id is not None,
            channel_id=linked.channel_id,
            message_id=linked.message_id,
            sections=[InformationsSection(s) for s in linked.sections if s in InformationsSection],
            texts=linked.texts,
            defaults=cog().default_texts(),
            updated_at=linked.updated_at,
            result=result,
        )

    @router.get("/guilds/{guild_id}/message")
    async def get_message(guild_id: int) -> InformationsMessageResponse:
        return response(await SendCog.get_or_create(guild_id))

    @router.put("/guilds/{guild_id}/message")
    async def set_message(guild_id: int, payload: InformationsMessageRequest) -> InformationsMessageResponse:
        """Send a new message, or take over an existing one of the bot, and remember it."""
        guild = bot.get_guild(guild_id)
        if guild is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Guild not found")
        channel = guild.get_channel(payload.channel_id)
        if not isinstance(channel, discord.TextChannel):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "channel_id must be a text channel in this guild")
        if payload.message_id is not None:
            try:
                existing = await channel.fetch_message(payload.message_id)
            except discord.NotFound as e:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found") from e
            except discord.HTTPException as e:
                raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not read the message") from e
            if bot.user is None or existing.author.id != bot.user.id:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "The message must have been sent by the bot")
        sender = cog()
        try:
            message = await sender.send(
                guild_id, channel, payload.sections, await sender.edited_texts(guild_id), message_id=payload.message_id
            )
        except MessageTooLongError as e:
            raise _too_long(e) from e
        except discord.Forbidden as e:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "The bot cannot send messages in this channel") from e
        except discord.HTTPException as e:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not send the message") from e
        return response(
            await SendCog.remember(guild_id, channel.id, message.id, payload.sections), RefreshResult.UPDATED
        )

    @router.put("/guilds/{guild_id}/texts")
    async def set_texts(guild_id: int, payload: InformationsTexts) -> InformationsMessageResponse:
        """Replace the edited texts (`null` for a default one), then update the message if one is linked.

        Refused (422) when the message would go over Discord's limit of 4000 characters.
        """
        sender = cog()
        linked = await SendCog.get_or_create(guild_id)
        sections = [InformationsSection(s) for s in linked.sections if s in InformationsSection] or list(
            InformationsSection
        )
        try:
            await sender.build_message(guild_id, sender.texts(payload), sections)
        except MessageTooLongError as e:
            raise _too_long(e) from e
        linked.texts = payload
        await linked.save(update_fields=["texts", "updated_at"])
        return response(linked, await sender.refresh(guild_id))

    @router.post("/guilds/{guild_id}/message/refresh")
    async def refresh_message(guild_id: int) -> InformationsMessageResponse:
        """Rebuild the remembered message with the current data. 409 if none is linked."""
        result = await cog().refresh(guild_id)
        if result is RefreshResult.NOT_LINKED:
            raise HTTPException(status.HTTP_409_CONFLICT, "No information message is linked")
        return response(await SendCog.get_or_create(guild_id), result)

    @router.delete("/guilds/{guild_id}/message", status_code=status.HTTP_204_NO_CONTENT)
    async def forget_message(guild_id: int) -> Response:
        """Stop keeping the message up to date. The message stays in the channel, the texts are kept."""
        await InformationsMessage.filter(guild_id=guild_id).update(channel_id=None, message_id=None)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    app.include_router(router)


__all__ = ("InformationsMessageRequest", "InformationsMessageResponse", "setup_webserver")
