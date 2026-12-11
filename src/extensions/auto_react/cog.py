# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from typing import TYPE_CHECKING, final
from uuid import UUID

import discord

from src import custom, i18n
from src.database.models import AutoReact, AutoReactMatchMode
from src.log import logger as base_logger

from .logic import AttachmentInfo, MessageFacts, Rule, RuleIndex, met_criteria
from .translations import ExtensionStrings
from .views import AutoReactModal, describe_criteria, rule_list_view

if TYPE_CHECKING:
    from src.i18n.classes import RawTranslation

logger = base_logger.getChild("auto_react")

UNKNOWN_EMOJI = 10014
UNKNOWN_MESSAGE = 10008
AUTOCOMPLETE_MAX_CHOICES = 25
CHOICE_NAME_MAX_LENGTH = 100

REACTABLE_MESSAGE_TYPES: frozenset[discord.MessageType] = frozenset(
    {discord.MessageType.default, discord.MessageType.reply}
)
"""Messages members write, leaving out joins, pins, boosts and other system messages."""


def localize(strings: "dict[str, RawTranslation]", locale: str | None) -> ExtensionStrings:
    """Localize the extension's strings.

    Args:
        strings: The extension's raw strings.
        locale: The locale to localize for, `None` for the default one.

    Returns:
        The typed, localized strings.

    """
    return i18n.typed(i18n.apply_locale(strings, locale), ExtensionStrings)


@final
class AutoReactCog(discord.Cog):
    """Reacts to the messages of watched channels, and lets admins manage the rules."""

    def __init__(self, bot: custom.Bot, strings: "dict[str, RawTranslation]") -> None:
        self.bot: custom.Bot = bot
        self.strings: dict[str, RawTranslation] = strings
        self.index: RuleIndex = RuleIndex()

    async def reload(self) -> None:
        """Load the enabled rules from the database into the index the message listener reads."""
        rules = await AutoReact.filter(enabled=True).order_by("created_at")
        self.index = RuleIndex(Rule.from_model(rule) for rule in rules)
        logger.info(f"Loaded {len(self.index)} auto reaction rules")

    @discord.Cog.listener("on_ready", once=True)
    async def load_rules(self) -> None:
        await self.reload()

    async def _disable(self, rule: Rule) -> None:
        await AutoReact.filter(id=rule.id).update(enabled=False)
        await self.reload()

    @discord.Cog.listener("on_message")
    async def react(self, message: discord.Message) -> None:
        if message.guild is None or message.type not in REACTABLE_MESSAGE_TYPES:
            return
        if self.bot.user is not None and message.author.id == self.bot.user.id:
            return
        channel = message.channel
        parent_id = channel.parent_id if isinstance(channel, discord.Thread) else None
        rules = self.index.rules_for(channel.id, parent_id)
        if not rules:
            return

        facts = MessageFacts(
            content=message.content,
            attachments=tuple(AttachmentInfo(a.content_type, a.filename) for a in message.attachments),
        )
        met = met_criteria(facts)
        from_bot = message.author.bot or message.webhook_id is not None
        for rule in rules:
            if not rule.accepts(met, from_bot=from_bot):
                continue
            try:
                await message.add_reaction(discord.PartialEmoji.from_str(rule.emoji))
            except discord.Forbidden:
                logger.warning(f"Missing permissions to react in channel {channel.id}, rule {rule.id}")
                return
            except discord.HTTPException as e:
                if e.code == UNKNOWN_MESSAGE:
                    return
                if e.code == UNKNOWN_EMOJI:
                    logger.warning(f"Emoji {rule.emoji} of rule {rule.id} no longer exists, disabling the rule")
                    await self._disable(rule)
                    continue
                logger.exception(f"Could not react with {rule.emoji} to message {message.id}")

    auto_react = discord.SlashCommandGroup(
        "auto-react",
        default_member_permissions=discord.Permissions(administrator=True),
        contexts={discord.InteractionContextType.guild},
    )

    async def _rule_choices(self, ctx: discord.AutocompleteContext) -> list[discord.OptionChoice]:
        interaction = ctx.interaction
        if interaction.guild_id is None:
            return []
        t = localize(self.strings, interaction.locale)
        query = str(ctx.value or "").casefold()
        choices: list[discord.OptionChoice] = []
        for rule in await AutoReact.filter(guild_id=interaction.guild_id).order_by("channel_id", "created_at"):
            channel = self.bot.get_channel(rule.channel_id)
            channel_name = f"#{channel.name}" if isinstance(channel, discord.abc.GuildChannel) else t.unknown_channel
            criteria = describe_criteria(t, rule.criteria, AutoReactMatchMode(rule.match_mode))
            name = f"{channel_name} {rule.emoji} {criteria}"
            if query in name.casefold():
                choices.append(discord.OptionChoice(name=name[:CHOICE_NAME_MAX_LENGTH], value=str(rule.id)))
            if len(choices) == AUTOCOMPLETE_MAX_CHOICES:
                break
        return choices

    async def _get_rule(self, ctx: custom.ApplicationContext, rule_id: str) -> AutoReact | None:
        assert ctx.guild is not None
        try:
            uuid = UUID(rule_id)
        except ValueError:
            return None
        return await AutoReact.get_or_none(id=uuid, guild_id=ctx.guild.id)

    @auto_react.command()
    async def add(self, ctx: custom.ApplicationContext) -> None:
        t = localize(self.strings, ctx.locale)
        channel_id = ctx.channel.id if isinstance(ctx.channel, discord.abc.GuildChannel) else None
        await ctx.send_modal(AutoReactModal(self.bot, t, self.reload, default_channel_id=channel_id))

    @auto_react.command()
    @discord.option("rule", str, autocomplete=_rule_choices)
    async def edit(self, ctx: custom.ApplicationContext, rule: str) -> None:
        t = localize(self.strings, ctx.locale)
        found = await self._get_rule(ctx, rule)
        if found is None:
            await ctx.respond(t.rule_not_found, ephemeral=True)
            return
        await ctx.send_modal(AutoReactModal(self.bot, t, self.reload, rule=found))

    @auto_react.command()
    @discord.option("rule", str, autocomplete=_rule_choices)
    async def remove(self, ctx: custom.ApplicationContext, rule: str) -> None:
        t = localize(self.strings, ctx.locale)
        found = await self._get_rule(ctx, rule)
        if found is None:
            await ctx.respond(t.rule_not_found, ephemeral=True)
            return
        await found.delete()
        await self.reload()
        await ctx.respond(t.rule_removed.format(emoji=found.emoji, channel=f"<#{found.channel_id}>"), ephemeral=True)

    @auto_react.command(name="list")
    async def list_rules(self, ctx: custom.ApplicationContext) -> None:
        assert ctx.guild is not None
        t = localize(self.strings, ctx.locale)
        rules = await AutoReact.filter(guild_id=ctx.guild.id).order_by("channel_id", "created_at")
        await ctx.respond(view=rule_list_view(t, rules), ephemeral=True)


__all__ = ("AutoReactCog",)
