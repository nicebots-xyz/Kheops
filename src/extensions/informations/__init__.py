# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from src import custom

from .cog import RefreshResult, SendCog, refresh_informations_message
from .webserver import setup_webserver

default: dict[str, bool] = {"enabled": True}


def setup(bot: custom.Bot) -> None:
    bot.add_cog(SendCog(bot=bot))


__all__ = ("RefreshResult", "default", "refresh_informations_message", "setup", "setup_webserver")
