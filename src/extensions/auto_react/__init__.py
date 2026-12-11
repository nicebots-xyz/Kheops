# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz
from typing import TYPE_CHECKING, cast

from src import custom

from .cog import AutoReactCog

if TYPE_CHECKING:
    from src.i18n.classes import RawTranslation
    from src.startup.types import ExtensionConfig

default: dict[str, bool] = {"enabled": False}


def setup(bot: custom.Bot, config: "ExtensionConfig") -> None:
    # Discord leaves a message's text and attachments out of events without the privileged message
    # content intent, and the criteria need both. It must also be enabled in the developer portal.
    bot.intents.message_content = True
    strings = cast("dict[str, RawTranslation]", config.get("translations") or {})
    bot.add_cog(AutoReactCog(bot, strings))


__all__ = ("default", "setup")
