# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from uuid import uuid4

import pytest

from src.database.models import AutoReactCriterion, AutoReactMatchMode
from src.extensions.auto_react.logic import (
    AttachmentInfo,
    KnownEmoji,
    MessageFacts,
    Rule,
    RuleIndex,
    is_unicode_emoji,
    matches,
    met_criteria,
    parse_emoji,
)

IMAGE = AutoReactCriterion.IMAGE
VIDEO = AutoReactCriterion.VIDEO
ATTACHMENT = AutoReactCriterion.ATTACHMENT
LINK = AutoReactCriterion.LINK

PARTY = KnownEmoji(id=111111111111111111, name="party", animated=False)
SPIN = KnownEmoji(id=222222222222222222, name="spin", animated=True)
OTHER_PARTY = KnownEmoji(id=333333333333333333, name="party", animated=False)


@pytest.mark.parametrize("value", ["👍", "❤️", "❤", "1️⃣", "🇫🇷", "👨‍👩‍👧‍👦", "👍🏽", "🏴󠁧󠁢󠁳󠁣󠁴󠁿", "‼️", "©️"])
def test_unicode_emojis_are_accepted(value: str) -> None:
    assert is_unicode_emoji(value)


@pytest.mark.parametrize("value", ["", "a", "ok", "1", "#", "👍 👍", "é", "<:x:1>", "😀" * 40])
def test_non_emojis_are_rejected(value: str) -> None:
    assert not is_unicode_emoji(value)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("👍", "👍"),
        ("  👍  ", "👍"),
        ("<:party:111111111111111111>", "<:party:111111111111111111>"),
        ("party:111111111111111111", "<:party:111111111111111111>"),
        ("<a:spin:222222222222222222>", "<a:spin:222222222222222222>"),
        ("<:wrongname:222222222222222222>", "<a:spin:222222222222222222>"),
        (":party:", "<:party:111111111111111111>"),
        ("party", "<:party:111111111111111111>"),
        ("PARTY", "<:party:111111111111111111>"),
        ("spin", "<a:spin:222222222222222222>"),
    ],
)
def test_parse_emoji(raw: str, expected: str) -> None:
    assert parse_emoji(raw, [PARTY, SPIN, OTHER_PARTY]) == expected


@pytest.mark.parametrize("raw", ["<:gone:999999999999999999>", ":thumbsup:", "nope", "hello world", ""])
def test_parse_emoji_rejects_unusable(raw: str) -> None:
    assert parse_emoji(raw, [PARTY, SPIN]) is None


def _facts(content: str = "", *attachments: tuple[str | None, str]) -> MessageFacts:
    return MessageFacts(content=content, attachments=tuple(AttachmentInfo(ct, name) for ct, name in attachments))


def test_plain_text_meets_nothing() -> None:
    assert met_criteria(_facts("hello")) == set()


def test_image_attachment() -> None:
    assert met_criteria(_facts("", ("image/png", "cat.png"))) == {IMAGE, ATTACHMENT}


def test_video_attachment() -> None:
    assert met_criteria(_facts("", ("video/mp4", "clip.mp4"))) == {VIDEO, ATTACHMENT}


def test_other_attachment() -> None:
    assert met_criteria(_facts("", ("application/pdf", "doc.pdf"))) == {ATTACHMENT}


def test_kind_falls_back_to_extension() -> None:
    assert met_criteria(_facts("", (None, "CAT.JPEG"))) == {IMAGE, ATTACHMENT}
    assert met_criteria(_facts("", (None, "clip.webm"))) == {VIDEO, ATTACHMENT}
    assert met_criteria(_facts("", (None, "noextension"))) == {ATTACHMENT}


def test_mime_type_wins_over_extension() -> None:
    assert met_criteria(_facts("", ("application/octet-stream", "fake.png"))) == {ATTACHMENT}


@pytest.mark.parametrize("content", ["look https://example.com", "<http://example.com/a?b=c>", "HTTPS://X.Y"])
def test_links(content: str) -> None:
    assert met_criteria(_facts(content)) == {LINK}


def test_not_links() -> None:
    assert met_criteria(_facts("example.com ftp://x https:// nothing")) == set()


def test_no_criteria_matches_everything() -> None:
    assert matches([], AutoReactMatchMode.ALL, set())
    assert matches([], AutoReactMatchMode.ANY, set())


def test_all_mode() -> None:
    assert matches([IMAGE, LINK], AutoReactMatchMode.ALL, {IMAGE, LINK, ATTACHMENT})
    assert not matches([IMAGE, LINK], AutoReactMatchMode.ALL, {IMAGE, ATTACHMENT})


def test_any_mode() -> None:
    assert matches([IMAGE, VIDEO], AutoReactMatchMode.ANY, {VIDEO, ATTACHMENT})
    assert not matches([IMAGE, VIDEO], AutoReactMatchMode.ANY, {ATTACHMENT, LINK})


def _rule(
    channel_id: int,
    *,
    criteria: frozenset[AutoReactCriterion] | None = None,
    ignore_bots: bool = True,
    include_threads: bool = False,
) -> Rule:
    return Rule(
        id=uuid4(),
        channel_id=channel_id,
        emoji="👍",
        criteria=criteria or frozenset(),
        match_mode=AutoReactMatchMode.ALL,
        ignore_bots=ignore_bots,
        include_threads=include_threads,
    )


def test_rule_ignores_bots_when_asked() -> None:
    assert not _rule(1).accepts(set(), from_bot=True)
    assert _rule(1, ignore_bots=False).accepts(set(), from_bot=True)
    assert _rule(1).accepts(set(), from_bot=False)


def test_rule_checks_criteria() -> None:
    rule = _rule(1, criteria=frozenset({IMAGE}))
    assert rule.accepts({IMAGE, ATTACHMENT}, from_bot=False)
    assert not rule.accepts({ATTACHMENT}, from_bot=False)


def test_index_finds_channel_rules() -> None:
    a, b = _rule(1), _rule(2)
    index = RuleIndex([a, b])
    assert len(index) == 2
    assert index.rules_for(1) == [a]
    assert index.rules_for(3) == []


def test_index_threads_only_with_include_threads() -> None:
    own, parent_with, parent_without = _rule(10), _rule(1, include_threads=True), _rule(1)
    index = RuleIndex([own, parent_with, parent_without])
    assert index.rules_for(10, parent_id=1) == [own, parent_with]
    assert index.rules_for(1) == [parent_with, parent_without]
