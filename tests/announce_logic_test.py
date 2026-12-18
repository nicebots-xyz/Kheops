# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

import asyncio
from dataclasses import dataclass
from datetime import date, time
from pathlib import Path
from zoneinfo import available_timezones

import discord
import pytest
import yaml

from src.database.models import TITLE_MAX_LENGTH_ANNOUNCEMENT
from src.extensions.announce.logic import can_schedule, parse_date, parse_time, sanitize_image_filename
from src.extensions.announce.send import (
    PLAIN_MESSAGE_MAX_LENGTH,
    AnnouncementMessage,
    ComponentsAnnouncement,
    PlainAnnouncement,
    build_message,
    localize,
    text_length,
)
from src.i18n.classes import RawTranslation


@dataclass
class _FakeSettings:
    allowed_role_ids: list[int]


def test_parse_date_valid() -> None:
    assert parse_date("24/12/2026") == date(2026, 12, 24)


def test_parse_date_invalid_format() -> None:
    with pytest.raises(ValueError, match="does not match format"):
        parse_date("not a date")


def test_parse_time_valid() -> None:
    assert parse_time("18:30") == time(18, 30)


def test_parse_time_invalid_format() -> None:
    with pytest.raises(ValueError, match="does not match format"):
        parse_time("not a time")


def test_can_schedule_admin_always() -> None:
    settings = _FakeSettings(allowed_role_ids=[])
    assert can_schedule([], is_admin=True, settings=settings) is True  # pyright: ignore[reportArgumentType]


def test_can_schedule_allowed_role() -> None:
    settings = _FakeSettings(allowed_role_ids=[1, 2])
    assert can_schedule([2, 3], is_admin=False, settings=settings) is True  # pyright: ignore[reportArgumentType]


def test_can_schedule_no_matching_role() -> None:
    settings = _FakeSettings(allowed_role_ids=[1, 2])
    assert can_schedule([3, 4], is_admin=False, settings=settings) is False  # pyright: ignore[reportArgumentType]


def test_can_schedule_no_roles_configured() -> None:
    settings = _FakeSettings(allowed_role_ids=[])
    assert can_schedule([1, 2], is_admin=False, settings=settings) is False  # pyright: ignore[reportArgumentType]


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("photo.PNG", "photo.png"),
        ("mon image (1).jpeg", "mon_image_1.jpeg"),
        ("../../etc/passwd.png", "passwd.png"),
        ("C:\\Users\\me\\été.webp", "t.webp"),
        ("???.gif", "image.gif"),
        ("x" * 200 + ".jpg", "x" * 60 + ".jpg"),
    ],
)
def test_sanitize_image_filename(filename: str, expected: str) -> None:
    assert sanitize_image_filename(filename) == expected


@pytest.mark.parametrize("filename", ["script.svg", "archive.zip", "no_extension", "image.png.exe"])
def test_sanitize_image_filename_rejects_non_images(filename: str) -> None:
    assert sanitize_image_filename(filename) is None


def test_text_length_counts_every_text_display() -> None:
    t = localize({"signature": RawTranslation({"en-US": "by {author}"})}, None)
    length = text_length(
        t=t,
        title="T" * TITLE_MAX_LENGTH_ANNOUNCEMENT,
        content="c" * 10,
        footer="f",
        role_ids_to_mention=[1, 22],
        created_by_id=333,
    )
    rendered = ["<@&1> <@&22>", "# " + "T" * TITLE_MAX_LENGTH_ANNOUNCEMENT, "c" * 10, "-# f", "by <@333>"]
    assert length == sum(len(text) for text in rendered)


_SIGNATURE = {"signature": RawTranslation({"en-US": "-# by {author}"})}


def _build_in_loop(**kwargs: object) -> AnnouncementMessage:
    """Build a message inside an event loop, which views need.

    Args:
        **kwargs: The arguments of `build_message`.

    Returns:
        The built message.

    """

    async def run() -> AnnouncementMessage:
        return build_message(**kwargs)  # pyright: ignore[reportArgumentType]

    return asyncio.run(run())


def test_build_message_without_image_is_plain() -> None:
    message = build_message(
        t=localize(_SIGNATURE, None),
        title="Title",
        content="Body",
        footer="Foot",
        role_ids_to_mention=[1, 22],
        created_by_id=333,
        image=None,
        image_filename=None,
        in_container=False,
    )
    assert isinstance(message, PlainAnnouncement)
    assert message.content == "<@&1> <@&22>\n## Title\n\nBody\n\n-# Foot\n-# by <@333>"


def test_build_message_with_image_uses_components() -> None:
    message = _build_in_loop(
        t=localize(_SIGNATURE, None),
        title="Title",
        content="Body",
        footer=None,
        role_ids_to_mention=[],
        created_by_id=333,
        image=b"png",
        image_filename="image.png",
        in_container=False,
    )
    assert isinstance(message, ComponentsAnnouncement)
    assert len(message.files) == 1


def test_build_message_too_long_for_plain_uses_components() -> None:
    message = _build_in_loop(
        t=localize(_SIGNATURE, None),
        title="Title",
        content="c" * PLAIN_MESSAGE_MAX_LENGTH,
        footer=None,
        role_ids_to_mention=[],
        created_by_id=333,
        image=None,
        image_filename=None,
        in_container=False,
    )
    assert isinstance(message, ComponentsAnnouncement)


def test_build_message_only_pings_selected_roles() -> None:
    mentions = build_message(
        t=localize(_SIGNATURE, None),
        title="Title",
        content="@everyone <@4>",
        footer=None,
        role_ids_to_mention=[1, 22],
        created_by_id=333,
        image=None,
        image_filename=None,
        in_container=False,
    ).allowed_mentions.to_dict()
    assert mentions["parse"] == []
    assert mentions["roles"] == [1, 22]
    assert "users" not in mentions


@pytest.mark.parametrize(("image", "image_filename"), [(None, None), (b"png", "image.png")])
def test_build_message_in_container_wraps_everything(image: bytes | None, image_filename: str | None) -> None:
    message = _build_in_loop(
        t=localize(_SIGNATURE, None),
        title="Title",
        content="Body",
        footer="Foot",
        role_ids_to_mention=[1],
        created_by_id=333,
        image=image,
        image_filename=image_filename,
        in_container=True,
    )
    assert isinstance(message, ComponentsAnnouncement)
    (container,) = message.view.to_components()
    assert container["type"] == discord.ComponentType.container.value
    kinds = [component["type"] for component in container["components"]]
    expected = [discord.ComponentType.text_display.value] * 5
    if image is not None:
        expected.insert(2, discord.ComponentType.media_gallery.value)
    assert kinds == expected


_LABEL_DESCRIPTION_MAX_LENGTH = 100
_ANNOUNCE_TRANSLATIONS = Path("src/extensions/announce/translations.yml")


@pytest.mark.parametrize(
    "key", ["announcement_image_description", "schedule_date_description", "schedule_send_now_hint"]
)
def test_label_descriptions_fit_discord_limit(key: str) -> None:
    strings: dict[str, dict[str, str]] = yaml.safe_load(_ANNOUNCE_TRANSLATIONS.read_text(encoding="utf-8"))["strings"]
    longest_timezone = max(available_timezones(), key=len)
    for locale, value in strings[key].items():
        rendered = value.format(timezone=longest_timezone)
        assert len(rendered) <= _LABEL_DESCRIPTION_MAX_LENGTH, f"{key} [{locale}] is {len(rendered)} characters"
