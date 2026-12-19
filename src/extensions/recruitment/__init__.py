# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from .webserver import setup_webserver

default: dict[str, str | bool] = {"enabled": True, "dashboard_url": "https://kheops.stackrio.fr"}

__all__ = ("default", "setup_webserver")
