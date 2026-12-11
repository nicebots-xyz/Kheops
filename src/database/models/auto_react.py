# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from tortoise import fields
from tortoise.models import Model

EMOJI_MAX_LENGTH = 100
"""Room for a custom emoji's `<a:name:id>` form: 32 characters of name, a 20 digit ID and the markup."""

MAX_RULES_PER_CHANNEL = 20
"""Discord caps a message at 20 distinct reactions, so more rules on one channel could never all apply."""


class AutoReactCriterion(StrEnum):
    """Something a message must hold for an auto reaction rule to react to it."""

    IMAGE = "image"
    VIDEO = "video"
    ATTACHMENT = "attachment"
    LINK = "link"


class AutoReactMatchMode(StrEnum):
    """How the criteria of a rule combine."""

    ALL = "all"
    ANY = "any"


class AutoReact(Model):
    """A rule reacting with one emoji to the messages of one channel.

    Attributes:
        id: The rule's ID.
        guild_id: The guild the channel belongs to.
        channel_id: The channel whose messages get the reaction.
        emoji: The emoji, as a unicode emoji or a custom emoji's `<:name:id>` / `<a:name:id>` form.
        criteria: What a message must hold to get the reaction, every message when empty.
        match_mode: Whether a message must meet all the criteria or any of them.
        enabled: Whether the rule reacts at all.
        ignore_bots: Whether messages from bots and webhooks are left alone.
        include_threads: Whether messages of the channel's threads and forum posts also get the reaction.
        created_by_id: The member who created the rule.

    """

    id: fields.Field[UUID] = fields.UUIDField(pk=True)

    guild_id: fields.Field[int] = fields.BigIntField(db_index=True)
    channel_id: fields.Field[int] = fields.BigIntField(db_index=True)
    emoji: fields.Field[str] = fields.CharField(max_length=EMOJI_MAX_LENGTH)
    criteria: fields.Field[list[str]] = fields.JSONField(default=list)
    match_mode: AutoReactMatchMode = fields.CharEnumField(enum_type=AutoReactMatchMode, default=AutoReactMatchMode.ALL)
    enabled: fields.Field[bool] = fields.BooleanField(default=True)
    ignore_bots: fields.Field[bool] = fields.BooleanField(default=True)
    include_threads: fields.Field[bool] = fields.BooleanField(default=False)
    created_by_id: fields.Field[int] = fields.BigIntField()

    created_at: fields.Field[datetime] = fields.DatetimeField(auto_now_add=True)
    updated_at: fields.Field[datetime] = fields.DatetimeField(auto_now=True)

    class Meta(Model.Meta):
        unique_together: tuple[tuple[str, ...], ...] = (("channel_id", "emoji"),)


__all__ = ("EMOJI_MAX_LENGTH", "MAX_RULES_PER_CHANNEL", "AutoReact", "AutoReactCriterion", "AutoReactMatchMode")
