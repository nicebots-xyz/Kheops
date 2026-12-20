# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""Discord side of recruitment: the staff channel messages and the candidate's DMs.

Nothing here is written in the code: texts, mentions, status names and colours all come from
`RecruitmentSettings.templates` and the positions' leads, both edited from the dashboard.

Every failure is logged and swallowed: a Discord hiccup must never lose an application that is
already saved. A DM that can't be delivered (closed DMs, member gone) is recorded in the
application's history so the staff knows to reach out another way.
"""

from typing import Never

import discord
from discord.ui import Container, DesignerView, TextDisplay

from src.database.models import ApplicationEventKind, RecruitmentApplication, RecruitmentSettings
from src.database.models.recruitment_templates import SITE_PLACEHOLDER_PREFIX, RecruitmentTemplates, placeholders_in
from src.log import logger as base_logger

from .logic import COMMON_SCORE_KEY, lead_ids_for, render_template
from .queries import add_event

logger = base_logger.getChild("recruitment")


def position_names(application: RecruitmentApplication) -> dict[str, str]:
    """Names of the positions an application was made for, as they were named at the time."""
    return {position.id: position.name for position in application.form_snapshot.positions}


def _chosen(application: RecruitmentApplication) -> list[str]:
    return [pid for pid in (application.primary_position_id, *application.secondary_position_ids) if pid]


def _scores_line(application: RecruitmentApplication, names: dict[str, str], common_label: str) -> str:
    parts: list[str] = []
    for key, value in application.scores.root.items():
        label = common_label if key == COMMON_SCORE_KEY else names.get(key, key)
        parts.append(f"{label} {value.score}/{value.max}")
    return " · ".join(parts)


def _timestamp(application: RecruitmentApplication) -> str:
    return f"<t:{int(application.interview_at.timestamp())}:F>" if application.interview_at is not None else ""


def staff_values(
    application: RecruitmentApplication, settings: RecruitmentSettings, dashboard_url: str
) -> dict[str, str]:
    """Compute the placeholder values of the staff channel message."""
    templates = settings.templates
    names = position_names(application)
    chosen = _chosen(application)
    # Leads come from the live form, so a new lead is the one mentioned on later applications.
    leads = lead_ids_for(settings.form, chosen)
    others = [member_id for member_id in templates.staff_mention_ids if member_id not in leads]
    mentions = [f"<@{member_id}>" for member_id in others] + [
        f"<@&{role_id}>" for role_id in templates.staff_mention_role_ids
    ]
    values = {
        "candidat": f"<@{application.member_id}> ({application.member_name})",
        "pseudo": application.member_name,
        "member_id": str(application.member_id),
        "poste_principal": names.get(application.primary_position_id or "", templates.none_label),
        "postes_complementaires": ", ".join(names.get(pid, pid) for pid in application.secondary_position_ids)
        or templates.none_label,
        "postes": ", ".join(names.get(pid, pid) for pid in chosen),
        "score": _scores_line(application, names, templates.common_score_label),
        "statut": templates.status_labels.get(application.status.value, application.status.value),
        "date_entretien": _timestamp(application),
        "assigne": f"<@{application.assigned_to_id}>" if application.assigned_to_id is not None else "",
        "envoyee_le": f"<t:{int(application.submitted_at.timestamp())}:D>",
        "responsables": " ".join(f"<@{member_id}>" for member_id in leads),
        "mentions": " ".join(mentions),
        "ancien_staff": templates.left_staff_label if application.left_staff else "",
        "lien": f"{dashboard_url.rstrip('/')}/dashboard/recrutement/{application.id}",
    }
    values.update({f"{SITE_PLACEHOLDER_PREFIX}{key}": value for key, value in application.site_values.root.items()})
    return values


def _render_staff(template: str, values: dict[str, str]) -> str:
    # A `{site_<key>}` the dashboard hasn't set yet counts as empty, not as an unknown placeholder.
    unset = {name for name in placeholders_in(template) if name.startswith(SITE_PLACEHOLDER_PREFIX)} - set(values)
    return render_template(template, {**values, **dict.fromkeys(unset, "")})


def _colour(templates: RecruitmentTemplates, status: str) -> discord.Colour:
    return discord.Colour(int(templates.status_colours.get(status, "#8a5cff").lstrip("#"), 16))


def _view(text: str, colour: discord.Colour) -> DesignerView:
    return DesignerView(Container[DesignerView](TextDisplay[DesignerView, Never](text), colour=colour))


def staff_message_text(application: RecruitmentApplication, settings: RecruitmentSettings, dashboard_url: str) -> str:
    """Render the staff channel message of an application, as it would be posted."""
    return _render_staff(settings.templates.staff_message, staff_values(application, settings, dashboard_url))


def allowed_mentions(templates: RecruitmentTemplates) -> discord.AllowedMentions:
    """Members may be pinged, roles only when listed in the settings, @everyone never."""
    return discord.AllowedMentions(
        everyone=False,
        users=True,
        roles=[discord.Object(id=role_id) for role_id in templates.staff_mention_role_ids],
        replied_user=False,
    )


async def sync_staff_message(
    bot: discord.Client, application: RecruitmentApplication, settings: RecruitmentSettings, dashboard_url: str
) -> None:
    """Post the staff channel message for a new application, or refresh the existing one."""
    view = _view(
        staff_message_text(application, settings, dashboard_url), _colour(settings.templates, application.status.value)
    )
    mentions = allowed_mentions(settings.templates)
    if application.staff_channel_id is not None and application.staff_message_id is not None:
        channel = bot.get_partial_messageable(application.staff_channel_id)
        try:
            message = await channel.fetch_message(application.staff_message_id)
            # An edit never pings again, the mentions only notify when the message is first posted.
            await message.edit(view=view, allowed_mentions=mentions)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            logger.warning(f"Could not refresh the staff message of application {application.id}")
        return

    channel_id = settings.staff_channel_id
    if channel_id is None:
        return
    try:
        message = await bot.get_partial_messageable(channel_id).send(view=view, allowed_mentions=mentions)
    except (discord.Forbidden, discord.HTTPException):
        logger.exception(f"Failed to post application {application.id} in channel {channel_id}")
        return
    application.staff_channel_id = channel_id
    application.staff_message_id = message.id
    await application.save(update_fields=["staff_channel_id", "staff_message_id"])


async def post_staff_message(
    bot: discord.Client, settings: RecruitmentSettings, text: str, *, colour: str | None = None
) -> int | None:
    """Post a free message (written by the dashboard) in the staff channel. Returns its id."""
    if settings.staff_channel_id is None:
        return None
    accent = discord.Colour(int(colour.lstrip("#"), 16)) if colour else None
    view = DesignerView(Container[DesignerView](TextDisplay[DesignerView, Never](text), colour=accent))
    try:
        message = await bot.get_partial_messageable(settings.staff_channel_id).send(
            view=view, allowed_mentions=allowed_mentions(settings.templates)
        )
    except (discord.Forbidden, discord.HTTPException):
        logger.exception(f"Failed to post a message in channel {settings.staff_channel_id}")
        return None
    return message.id


def dm_text(
    application: RecruitmentApplication,
    templates: RecruitmentTemplates,
    dashboard_url: str,
    *,
    submitted: bool = False,
    message: str | None = None,
) -> str | None:
    """Build the DM for the application's current status (or its reception), `None` when that step sends none."""
    kind = "received" if submitted else application.status.value
    template: str = getattr(templates.dms, kind, "")
    if not template.strip():
        return None
    names = position_names(application)
    values = {
        "pseudo": application.member_name,
        "postes": ", ".join(names.get(pid, pid) for pid in _chosen(application)),
        "statut": templates.status_labels.get(application.status.value, application.status.value),
        "date_entretien": _timestamp(application) or "(date à préciser)",
        "message": message or "",
        "lien": f"{dashboard_url.rstrip('/')}/recrutement",
    }
    return render_template(template, values) or None


async def send_dm(
    bot: discord.Client, application: RecruitmentApplication, text: str, *, actor_id: int | None = None
) -> bool:
    """DM the candidate, recording a failure in the application's history. Returns whether it was sent."""
    try:
        user = bot.get_user(application.member_id) or await bot.fetch_user(application.member_id)
        await user.send(text, allowed_mentions=discord.AllowedMentions.none())
    except (discord.NotFound, discord.Forbidden, discord.HTTPException) as e:
        logger.info(f"Could not DM the candidate of application {application.id}: {e}")
        await add_event(application, ApplicationEventKind.DM_FAILED, actor_id=actor_id, data={"error": str(e)[:200]})
        return False
    return True


__all__ = (
    "allowed_mentions",
    "dm_text",
    "position_names",
    "post_staff_message",
    "send_dm",
    "staff_message_text",
    "staff_values",
    "sync_staff_message",
)
