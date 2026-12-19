# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from pydantic import BaseModel, HttpUrl


class RecruitmentConfig(BaseModel):
    """Configuration of the recruitment extension.

    Attributes:
        enabled: Whether the extension is loaded.
        dashboard_url: Base URL of the admin dashboard, used for the links in the staff channel
            message (`/dashboard/recrutement/<id>`) and in the candidate's DMs (`/recrutement`).

    """

    enabled: bool = True
    dashboard_url: HttpUrl = HttpUrl("https://kheops.stackrio.fr")


__all__ = ("RecruitmentConfig",)
