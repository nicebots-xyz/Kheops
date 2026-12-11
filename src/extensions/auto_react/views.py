# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from typing import TYPE_CHECKING, Never, final, override

import discord
from discord.ui import (
    ChannelSelect,
    CheckboxGroup,
    Container,
    DesignerModal,
    DesignerView,
    Label,
    StringSelect,
    TextDisplay,
    TextInput,
)
from tortoise.exceptions import IntegrityError

from src.database.models import (
    EMOJI_MAX_LENGTH_AUTO_REACT,
    MAX_RULES_PER_CHANNEL_AUTO_REACT,
    AutoReact,
    AutoReactCriterion,
    AutoReactMatchMode,
    Guild,
)

from .logic import KnownEmoji, parse_emoji

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Sequence

    from .translations import ExtensionStrings

    type _OnChange = Callable[[], Coroutine[None, None, None]]

WATCHABLE_CHANNEL_TYPES: list[discord.ChannelType] = [
    discord.ChannelType.text,
    discord.ChannelType.news,
    discord.ChannelType.forum,
    discord.ChannelType.media,
    discord.ChannelType.voice,
    discord.ChannelType.stage_voice,
]
"""Channels members post messages in, directly or through the posts of a forum."""

OPTION_ENABLED = "enabled"
OPTION_IGNORE_BOTS = "ignore_bots"
OPTION_INCLUDE_THREADS = "include_threads"


def known_emojis(bot: discord.Client, guild: discord.Guild) -> list[KnownEmoji]:
    """List the custom emojis the bot can react with, the guild's own first.

    Args:
        bot: The bot.
        guild: The guild the rule is made in.

    Returns:
        The custom emojis, the guild's first so they win name clashes.

    """
    own = [KnownEmoji(e.id, e.name, e.animated) for e in guild.emojis]
    others = [
        KnownEmoji(e.id, e.name, e.animated)
        for e in bot.emojis
        if not (isinstance(e, discord.GuildEmoji) and e.guild_id == guild.id)
    ]
    return own + others


def criterion_texts(t: "ExtensionStrings", criterion: AutoReactCriterion) -> tuple[str, str]:
    """Name and describe a criterion.

    Args:
        t: The localized strings.
        criterion: The criterion.

    Returns:
        The criterion's localized name and description.

    """
    match criterion:
        case AutoReactCriterion.IMAGE:
            return t.criterion_image, t.criterion_image_description
        case AutoReactCriterion.VIDEO:
            return t.criterion_video, t.criterion_video_description
        case AutoReactCriterion.ATTACHMENT:
            return t.criterion_attachment, t.criterion_attachment_description
        case AutoReactCriterion.LINK:
            return t.criterion_link, t.criterion_link_description


def match_mode_label(t: "ExtensionStrings", mode: AutoReactMatchMode) -> str:
    """Describe a match mode.

    Args:
        t: The localized strings.
        mode: The match mode.

    Returns:
        The match mode's localized description.

    """
    match mode:
        case AutoReactMatchMode.ALL:
            return t.match_mode_all
        case AutoReactMatchMode.ANY:
            return t.match_mode_any


def describe_criteria(t: "ExtensionStrings", criteria: "Sequence[str]", mode: AutoReactMatchMode) -> str:
    """Describe what a rule reacts to.

    Args:
        t: The localized strings.
        criteria: The rule's criteria.
        mode: How the criteria combine.

    Returns:
        The criteria joined by "and" or "or", or "every message" without any.

    """
    if not criteria:
        return t.every_message
    joiner = t.criteria_all_joiner if mode is AutoReactMatchMode.ALL else t.criteria_any_joiner
    ordered = [c for c in AutoReactCriterion if c.value in criteria]
    return joiner.join(criterion_texts(t, c)[0] for c in ordered)


def missing_permissions(channel: discord.abc.GuildChannel) -> bool:
    """Tell whether the bot lacks what it needs to react in a channel.

    Args:
        channel: The watched channel.

    Returns:
        Whether reacting there would fail.

    """
    perms = channel.permissions_for(channel.guild.me)
    return not (perms.view_channel and perms.add_reactions and perms.read_message_history)


@final
class AutoReactModal(DesignerModal):
    """Creates or edits an auto reaction rule."""

    def __init__(
        self,
        bot: discord.Client,
        t: "ExtensionStrings",
        on_change: "_OnChange",
        *,
        rule: AutoReact | None = None,
        default_channel_id: int | None = None,
    ) -> None:
        super().__init__(title=t.modal_title_edit if rule else t.modal_title_add)
        self.bot = bot
        self.t = t
        self.on_change = on_change
        self.rule = rule

        channel_id = rule.channel_id if rule else default_channel_id
        self.channel_select = ChannelSelect(
            channel_types=WATCHABLE_CHANNEL_TYPES,
            min_values=1,
            max_values=1,
            required=True,
            default_values=[discord.Object(id=channel_id, type=discord.abc.GuildChannel)] if channel_id else [],
        )
        self.add_item(Label(label=t.channel_label, description=t.channel_description, item=self.channel_select))

        self.emoji_input = TextInput(
            style=discord.InputTextStyle.short,
            required=True,
            min_length=1,
            max_length=EMOJI_MAX_LENGTH_AUTO_REACT,
            value=rule.emoji if rule else None,
        )
        self.add_item(Label(label=t.emoji_label, description=t.emoji_description, item=self.emoji_input))

        criteria: set[str] = set(rule.criteria) if rule else set()
        self.criteria_group = CheckboxGroup(
            required=False,
            min_values=0,
            max_values=len(AutoReactCriterion),
            options=[
                discord.CheckboxGroupOption(
                    label=label,
                    description=description,
                    value=c.value,
                    default=c.value in criteria,
                )
                for c in AutoReactCriterion
                for label, description in (criterion_texts(t, c),)
            ],
        )
        self.add_item(Label(label=t.criteria_label, description=t.criteria_description, item=self.criteria_group))

        mode = rule.match_mode if rule else AutoReactMatchMode.ALL
        self.mode_select = StringSelect(
            min_values=1,
            max_values=1,
            required=True,
            options=[
                discord.SelectOption(label=match_mode_label(t, m), value=m.value, default=m is mode)
                for m in AutoReactMatchMode
            ],
        )
        self.add_item(Label(label=t.match_mode_label, item=self.mode_select))

        self.options_group = CheckboxGroup(
            required=False,
            min_values=0,
            max_values=3,
            options=[
                discord.CheckboxGroupOption(
                    label=t.option_enabled,
                    description=t.option_enabled_description,
                    value=OPTION_ENABLED,
                    default=rule.enabled if rule else True,
                ),
                discord.CheckboxGroupOption(
                    label=t.option_ignore_bots,
                    description=t.option_ignore_bots_description,
                    value=OPTION_IGNORE_BOTS,
                    default=rule.ignore_bots if rule else True,
                ),
                discord.CheckboxGroupOption(
                    label=t.option_include_threads,
                    description=t.option_include_threads_description,
                    value=OPTION_INCLUDE_THREADS,
                    default=rule.include_threads if rule else False,
                ),
            ],
        )
        self.add_item(Label(label=t.options_label, item=self.options_group))

    async def _fail(self, interaction: discord.Interaction, message: str) -> None:
        await interaction.respond(message, ephemeral=True)

    @override
    async def callback(self, interaction: discord.Interaction) -> None:
        t = self.t
        guild = interaction.guild
        assert guild is not None
        assert self.emoji_input.value is not None

        channel = guild.get_channel(self.channel_select.values[0].id) if self.channel_select.values else None
        if channel is None or isinstance(channel, discord.CategoryChannel):
            await self._fail(interaction, t.invalid_channel)
            return

        emoji = parse_emoji(self.emoji_input.value, known_emojis(self.bot, guild))
        if emoji is None:
            await self._fail(interaction, t.invalid_emoji.format(emoji=self.emoji_input.value.strip()))
            return

        criteria = [c.value for c in AutoReactCriterion if c.value in (self.criteria_group.values or [])]
        mode = AutoReactMatchMode((self.mode_select.values or [AutoReactMatchMode.ALL.value])[0])
        options = set(self.options_group.values or [])
        # A forum's messages all live in its posts, which are threads: watching it means watching them.
        include_threads = OPTION_INCLUDE_THREADS in options or isinstance(channel, discord.ForumChannel)

        others = AutoReact.filter(channel_id=channel.id)
        if self.rule is not None:
            others = others.exclude(id=self.rule.id)
        if await others.filter(emoji=emoji).exists():
            await self._fail(interaction, t.duplicate_rule.format(channel=channel.mention, emoji=emoji))
            return
        if await others.count() >= MAX_RULES_PER_CHANNEL_AUTO_REACT:
            await self._fail(
                interaction, t.too_many_rules.format(channel=channel.mention, count=MAX_RULES_PER_CHANNEL_AUTO_REACT)
            )
            return

        values: dict[str, object] = {
            "channel_id": channel.id,
            "emoji": emoji,
            "criteria": criteria,
            "match_mode": mode,
            "enabled": OPTION_ENABLED in options,
            "ignore_bots": OPTION_IGNORE_BOTS in options,
            "include_threads": include_threads,
        }
        if self.rule is None:
            await Guild.get_or_create(id=guild.id)
            saved = AutoReact(guild_id=guild.id, created_by_id=interaction.user.id if interaction.user else 0, **values)
            done = t.rule_created
        else:
            saved = self.rule
            if all(getattr(saved, key) == value for key, value in values.items()):
                await self._fail(interaction, t.rule_not_modified)
                return
            saved.update_from_dict(values)
            done = t.rule_updated
        try:
            await saved.save()
        except IntegrityError:
            await self._fail(interaction, t.duplicate_rule.format(channel=channel.mention, emoji=emoji))
            return
        await self.on_change()

        message = done.format(channel=channel.mention, emoji=emoji)
        if missing_permissions(channel):
            message += "\n" + t.missing_permissions.format(channel=channel.mention)
        await interaction.respond(message, ephemeral=True)


def _text(content: str) -> TextDisplay[DesignerView, Never]:
    return TextDisplay[DesignerView, Never](content)


def rule_list_view(t: "ExtensionStrings", rules: "Sequence[AutoReact]") -> DesignerView:
    """Show the auto reaction rules of a guild, grouped by channel.

    Args:
        t: The localized strings.
        rules: The guild's rules, ordered by channel.

    Returns:
        The view listing them.

    """
    container = Container[DesignerView](_text(t.list_title))
    if not rules:
        container.add_item(_text(t.list_empty))
    by_channel: dict[int, list[AutoReact]] = {}
    for rule in rules:
        by_channel.setdefault(rule.channel_id, []).append(rule)
    for channel_id, channel_rules in by_channel.items():
        lines = [f"### <#{channel_id}>"]
        for rule in channel_rules:
            lines.append(f"- {rule.emoji} {describe_criteria(t, rule.criteria, AutoReactMatchMode(rule.match_mode))}")
            tags = [
                tag
                for tag, shown in (
                    (t.tag_disabled, not rule.enabled),
                    (t.tag_threads, rule.include_threads),
                    (t.tag_bots, not rule.ignore_bots),
                )
                if shown
            ]
            if tags:
                lines.append("  -# " + ", ".join(tags))
        container.add_item(_text("\n".join(lines)))
    return DesignerView(container, timeout=None)


__all__ = ("AutoReactModal", "describe_criteria", "known_emojis", "rule_list_view")
