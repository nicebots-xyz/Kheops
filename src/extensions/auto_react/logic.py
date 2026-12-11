# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""Discord-free logic of the auto react extension: emoji parsing, criteria matching and rule lookup."""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Self, override
from uuid import UUID

from src.database.models import AutoReactCriterion, AutoReactMatchMode

if TYPE_CHECKING:
    from src.database.models import AutoReact

IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {"png", "jpg", "jpeg", "gif", "webp", "avif", "heic", "heif", "bmp", "tif", "tiff"}
)
VIDEO_EXTENSIONS: frozenset[str] = frozenset({"mp4", "mov", "webm", "mkv", "avi", "m4v"})

_LINK_RE = re.compile(r"https?://[^\s<>]+", re.IGNORECASE)
_CUSTOM_EMOJI_RE = re.compile(r"<?(?P<animated>a)?:?(?P<name>\w{2,32}):(?P<id>\d{15,25})>?")
_EMOJI_NAME_RE = re.compile(r":?(?P<name>\w{2,32}):?")

UNICODE_EMOJI_MAX_LENGTH = 32
"""Longer than any real emoji sequence, the longest ZWJ families and tag flags included."""

_KEYCAP_BASES = frozenset("#*0123456789")
_EMOJI_CATEGORIES = frozenset({"So", "Sk"})
_MODIFIER_CATEGORIES = frozenset({"Mn", "Me", "Cf"})
_EMOJI_PUNCTUATION = frozenset("‼⁉〰〽")


@dataclass(frozen=True, slots=True)
class KnownEmoji:
    """A custom emoji the bot can react with.

    Attributes:
        id: The emoji's ID.
        name: The emoji's name.
        animated: Whether the emoji is animated.

    """

    id: int
    name: str
    animated: bool

    @override
    def __str__(self) -> str:
        return f"<{'a' if self.animated else ''}:{self.name}:{self.id}>"


def is_unicode_emoji(value: str) -> bool:
    """Tell whether a string plausibly is a single unicode emoji (sequence).

    This is a heuristic: it accepts any short run of pictographic symbols and the modifiers, joiners and
    variation selectors emoji sequences are made of, so Discord stays the final judge.

    Args:
        value: The string to check.

    Returns:
        Whether the string looks like a unicode emoji.

    """
    if not value or len(value) > UNICODE_EMOJI_MAX_LENGTH:
        return False
    has_symbol = False
    for char in value:
        category = unicodedata.category(char)
        if char in _KEYCAP_BASES or category in _MODIFIER_CATEGORIES:
            has_symbol = has_symbol or char == "⃣"
            continue
        if ord(char) < 0x80 or (category not in _EMOJI_CATEGORIES and char not in _EMOJI_PUNCTUATION):
            return False
        has_symbol = True
    return has_symbol


def parse_emoji(raw: str, known: Sequence[KnownEmoji]) -> str | None:
    """Turn what a member typed into an emoji the bot can react with.

    Accepts a unicode emoji, a custom emoji's `<:name:id>`, `<a:name:id>` or `name:id` form, or the
    bare name of a custom emoji, with or without colons.

    Args:
        raw: What the member typed.
        known: The custom emojis the bot can use, the ones to prefer on a name clash first.

    Returns:
        The emoji in the form stored on a rule, or `None` when it is not one the bot can use.

    """
    value = raw.strip()
    if match := _CUSTOM_EMOJI_RE.fullmatch(value):
        emoji_id = int(match["id"])
        return next((str(emoji) for emoji in known if emoji.id == emoji_id), None)
    if match := _EMOJI_NAME_RE.fullmatch(value):
        name = match["name"]
        found = next((e for e in known if e.name == name), None) or next(
            (e for e in known if e.name.casefold() == name.casefold()), None
        )
        return str(found) if found else None
    return value if is_unicode_emoji(value) else None


@dataclass(frozen=True, slots=True)
class AttachmentInfo:
    """What the criteria look at in an attachment.

    Attributes:
        content_type: The attachment's MIME type, when Discord gave one.
        filename: The attachment's file name.

    """

    content_type: str | None
    filename: str

    @property
    def extension(self) -> str:
        """The file name's extension, lowercased, empty without one."""
        _, dot, extension = self.filename.rpartition(".")
        return extension.lower() if dot else ""

    def is_kind(self, mime_prefix: str, extensions: Collection[str]) -> bool:
        """Tell whether the attachment is of a kind, by MIME type or else by file extension.

        Args:
            mime_prefix: The MIME type prefix of the kind, such as `image/`.
            extensions: The file extensions of the kind.

        Returns:
            Whether the attachment is of that kind.

        """
        if self.content_type:
            return self.content_type.lower().startswith(mime_prefix)
        return self.extension in extensions


@dataclass(frozen=True, slots=True)
class MessageFacts:
    """What the criteria look at in a message.

    Attributes:
        content: The message's text.
        attachments: The message's attachments.

    """

    content: str
    attachments: tuple[AttachmentInfo, ...]


def met_criteria(facts: MessageFacts) -> set[AutoReactCriterion]:
    """List the criteria a message meets.

    Args:
        facts: The message.

    Returns:
        The criteria the message meets.

    """
    met: set[AutoReactCriterion] = set()
    if facts.attachments:
        met.add(AutoReactCriterion.ATTACHMENT)
    if any(a.is_kind("image/", IMAGE_EXTENSIONS) for a in facts.attachments):
        met.add(AutoReactCriterion.IMAGE)
    if any(a.is_kind("video/", VIDEO_EXTENSIONS) for a in facts.attachments):
        met.add(AutoReactCriterion.VIDEO)
    if _LINK_RE.search(facts.content):
        met.add(AutoReactCriterion.LINK)
    return met


def matches(
    criteria: Collection[AutoReactCriterion], mode: AutoReactMatchMode, met: Collection[AutoReactCriterion]
) -> bool:
    """Tell whether a message meeting `met` satisfies a rule's criteria.

    Args:
        criteria: The rule's criteria, matching every message when empty.
        mode: Whether all the criteria or any of them must be met.
        met: The criteria the message meets.

    Returns:
        Whether the rule applies to the message.

    """
    if not criteria:
        return True
    check = all if mode is AutoReactMatchMode.ALL else any
    return check(criterion in met for criterion in criteria)


@dataclass(frozen=True, slots=True, kw_only=True)
class Rule:
    """An enabled auto reaction rule, as the message listener needs it.

    Attributes:
        id: The rule's ID.
        channel_id: The watched channel.
        emoji: The emoji to react with.
        criteria: What a message must hold.
        match_mode: Whether all the criteria or any of them must be met.
        ignore_bots: Whether messages from bots and webhooks are left alone.
        include_threads: Whether the channel's threads and forum posts are watched too.

    """

    id: UUID
    channel_id: int
    emoji: str
    criteria: frozenset[AutoReactCriterion]
    match_mode: AutoReactMatchMode
    ignore_bots: bool
    include_threads: bool

    @classmethod
    def from_model(cls, model: "AutoReact") -> Self:
        """Snapshot a rule's database row.

        Args:
            model: The row.

        Returns:
            The rule.

        """
        return cls(
            id=model.id,
            channel_id=model.channel_id,
            emoji=model.emoji,
            criteria=frozenset(AutoReactCriterion(c) for c in model.criteria),
            match_mode=AutoReactMatchMode(model.match_mode),
            ignore_bots=model.ignore_bots,
            include_threads=model.include_threads,
        )

    def accepts(self, met: Collection[AutoReactCriterion], *, from_bot: bool) -> bool:
        """Tell whether the rule reacts to a message.

        Args:
            met: The criteria the message meets.
            from_bot: Whether the message comes from a bot or a webhook.

        Returns:
            Whether the rule reacts to the message.

        """
        if from_bot and self.ignore_bots:
            return False
        return matches(self.criteria, self.match_mode, met)


class RuleIndex:
    """The enabled rules, by watched channel."""

    def __init__(self, rules: Iterable[Rule] = ()) -> None:
        self._by_channel: defaultdict[int, list[Rule]] = defaultdict(list)
        for rule in rules:
            self._by_channel[rule.channel_id].append(rule)

    def __len__(self) -> int:
        return sum(len(rules) for rules in self._by_channel.values())

    def rules_for(self, channel_id: int, parent_id: int | None = None) -> list[Rule]:
        """List the rules watching a channel.

        Args:
            channel_id: The channel the message was sent in.
            parent_id: The channel's parent when it is a thread or a forum post, `None` otherwise.

        Returns:
            The rules of the channel itself, then the rules of its parent that include threads.

        """
        rules = list(self._by_channel.get(channel_id, ()))
        if parent_id is not None:
            rules.extend(rule for rule in self._by_channel.get(parent_id, ()) if rule.include_threads)
        return rules


__all__ = (
    "AttachmentInfo",
    "KnownEmoji",
    "MessageFacts",
    "Rule",
    "RuleIndex",
    "is_unicode_emoji",
    "matches",
    "met_criteria",
    "parse_emoji",
)
