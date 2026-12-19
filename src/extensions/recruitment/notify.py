# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""Discord side of recruitment: the staff channel message and the candidate's DMs.

Every failure here is logged and swallowed: a Discord hiccup must never lose an application that is
already saved. A DM that can't be delivered (closed DMs, member gone) is recorded in the
application's history so the staff knows to reach out another way.
"""

from typing import Never

import discord
from discord.ui import Container, DesignerView, TextDisplay

from src.database.models import (
    ApplicationEventKind,
    ApplicationStatus,
    RecruitmentApplication,
    RecruitmentSettings,
)
from src.log import logger as base_logger

from .logic import COMMON_SCORE_KEY
from .queries import add_event
from .schemas import FormSnapshot

logger = base_logger.getChild("recruitment")

STATUS_LABELS: dict[ApplicationStatus, str] = {
    ApplicationStatus.NEW: "Nouvelle",
    ApplicationStatus.REVIEWING: "En examen",
    ApplicationStatus.ON_HOLD: "En attente",
    ApplicationStatus.INTERVIEW: "Entretien planifié",
    ApplicationStatus.TRIAL: "Période d'essai",
    ApplicationStatus.ACCEPTED: "Acceptée",
    ApplicationStatus.REJECTED: "Refusée",
    ApplicationStatus.WITHDRAWN: "Retirée par le candidat",
}

STATUS_COLOURS: dict[ApplicationStatus, discord.Colour] = {
    ApplicationStatus.NEW: discord.Colour.from_rgb(138, 92, 255),
    ApplicationStatus.REVIEWING: discord.Colour.from_rgb(79, 156, 255),
    ApplicationStatus.ON_HOLD: discord.Colour.from_rgb(150, 150, 160),
    ApplicationStatus.INTERVIEW: discord.Colour.from_rgb(255, 181, 71),
    ApplicationStatus.TRIAL: discord.Colour.from_rgb(20, 184, 166),
    ApplicationStatus.ACCEPTED: discord.Colour.from_rgb(61, 220, 151),
    ApplicationStatus.REJECTED: discord.Colour.from_rgb(248, 113, 113),
    ApplicationStatus.WITHDRAWN: discord.Colour.from_rgb(110, 110, 120),
}


def position_names(application: RecruitmentApplication) -> dict[str, str]:
    """Names of the positions an application was made for, as they were named at the time."""
    snapshot = FormSnapshot.model_validate(application.form_snapshot)
    return {position.id: position.name for position in snapshot.positions}


def _scores_line(application: RecruitmentApplication, names: dict[str, str]) -> str:
    parts: list[str] = []
    for key, value in application.scores.items():
        label = "Tronc commun" if key == COMMON_SCORE_KEY else names.get(key, key)
        parts.append(f"{label} {value['score']}/{value['max']}")
    return " · ".join(parts)


def staff_view(application: RecruitmentApplication, dashboard_url: str) -> DesignerView:
    names = position_names(application)
    primary = names.get(application.primary_position_id or "", "Aucun")
    secondary = ", ".join(names.get(pid, pid) for pid in application.secondary_position_ids) or "Aucun"
    lines = [
        "## 📝 Candidature au staff",
        f"<@{application.member_id}> ({application.member_name})",
        f"**Poste principal :** {primary}",
        f"**Postes complémentaires :** {secondary}",
    ]
    scores = _scores_line(application, names)
    if scores:
        lines.append(f"**Score :** {scores}")
    lines.append(f"**Statut :** {STATUS_LABELS[application.status]}")
    if application.left_staff:
        lines.append("-# Ancien membre du staff")
    lines.append(f"[Ouvrir la fiche]({dashboard_url.rstrip('/')}/dashboard/recrutement/{application.id})")
    return DesignerView(
        Container[DesignerView](
            TextDisplay[DesignerView, Never]("\n".join(lines)), colour=STATUS_COLOURS[application.status]
        )
    )


async def sync_staff_message(
    bot: discord.Client, application: RecruitmentApplication, settings: RecruitmentSettings, dashboard_url: str
) -> None:
    """Post the staff channel message for a new application, or refresh the existing one."""
    view = staff_view(application, dashboard_url)
    if application.staff_channel_id is not None and application.staff_message_id is not None:
        channel = bot.get_partial_messageable(application.staff_channel_id)
        try:
            message = await channel.fetch_message(application.staff_message_id)
            await message.edit(view=view)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            logger.warning(f"Could not refresh the staff message of application {application.id}")
        return

    channel_id = settings.staff_channel_id
    if channel_id is None:
        return
    try:
        message = await bot.get_partial_messageable(channel_id).send(view=view)
    except (discord.Forbidden, discord.HTTPException):
        logger.exception(f"Failed to post application {application.id} in channel {channel_id}")
        return
    application.staff_channel_id = channel_id
    application.staff_message_id = message.id
    await application.save(update_fields=["staff_channel_id", "staff_message_id"])


#: DM body per status, `{when}` filled with the interview date. Statuses absent here send no DM.
_STATUS_DMS: dict[ApplicationStatus, tuple[str, str]] = {
    ApplicationStatus.INTERVIEW: (
        "Entretien planifié",
        "Ta candidature avance : un entretien est prévu {when}. Un membre du staff te contactera sur Discord.",
    ),
    ApplicationStatus.TRIAL: (
        "Période d'essai",
        "Bonne nouvelle, ta candidature passe en période d'essai. Le staff te donnera tous les détails.",
    ),
    ApplicationStatus.ACCEPTED: (
        "Candidature acceptée",
        "Félicitations, ta candidature a été acceptée. Bienvenue dans le staff !",
    ),
    ApplicationStatus.REJECTED: (
        "Candidature non retenue",
        "Ta candidature n'a pas été retenue cette fois. Merci pour ton intérêt et le temps que tu y as consacré.",
    ),
}


def dm_text(application: RecruitmentApplication, dashboard_url: str, *, submitted: bool = False) -> str | None:
    """Build the DM matching the application's current status, `None` for statuses that don't warrant one."""
    if submitted:
        title = "Candidature reçue"
        body = (
            f"Merci {application.member_name}, ta candidature au staff des Frères Poulain a bien été reçue. "
            + "Le staff va l'examiner et tu seras prévenu(e) ici à chaque étape."
        )
    elif application.status in _STATUS_DMS:
        title, template = _STATUS_DMS[application.status]
        when = (
            f"le <t:{int(application.interview_at.timestamp())}:F>"
            if application.interview_at is not None
            else "prochainement"
        )
        body = template.format(when=when)
    else:
        return None
    link = f"{dashboard_url.rstrip('/')}/recrutement"
    return f"## {title}\n{body}\n-# Suis ta candidature sur {link}"


async def send_dm(bot: discord.Client, application: RecruitmentApplication, text: str) -> bool:
    """DM the candidate, recording a failure in the application's history. Returns whether it was sent."""
    try:
        user = bot.get_user(application.member_id) or await bot.fetch_user(application.member_id)
        await user.send(text)
    except (discord.NotFound, discord.Forbidden, discord.HTTPException) as e:
        logger.info(f"Could not DM the candidate of application {application.id}: {e}")
        await add_event(application, ApplicationEventKind.DM_FAILED, actor_id=None, data={"error": str(e)[:200]})
        return False
    return True


__all__ = ("STATUS_LABELS", "dm_text", "position_names", "send_dm", "staff_view", "sync_staff_message")
