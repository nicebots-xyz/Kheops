# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""What the bot writes for recruitment, edited from the dashboard and stored on `RecruitmentSettings`.

Every text is a template: `{name}` placeholders are filled when the message is sent. A line whose
placeholders all come out empty is dropped, so an optional line (the score, the mentions) vanishes
instead of leaving a dangling label. The placeholders a template may use are checked on save.

`{site_<key>}` placeholders read the values the dashboard stores on each application
(`RecruitmentApplication.site_values`), so the dashboard can show its own data in the staff message
without any change to the bot.
"""

import re
from typing import Self

from pydantic import BaseModel, Field, RootModel, model_validator

from .recruitment_form import FormPosition

STAFF_TEMPLATE_MAX_LENGTH = 3000
DM_TEMPLATE_MAX_LENGTH = 1800
LABEL_MAX_LENGTH = 100
MAX_STAFF_MENTIONS = 10
MAX_SITE_VALUES = 30
SITE_VALUE_MAX_LENGTH = 1000
INFO_TEMPLATE_MAX_LENGTH = 3000

PLACEHOLDER_PATTERN = re.compile(r"\{([a-z0-9_]+)\}")
SITE_PLACEHOLDER_PREFIX = "site_"
#: Keys of `RecruitmentApplication.site_values`, usable as `{site_<key>}`.
SITE_KEY_PATTERN = re.compile(r"^[a-z0-9_]{1,40}$")
_COLOUR_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")

#: Application statuses, as stored (kept in step with `ApplicationStatus`, which can't be imported here).
STATUS_KEYS = ("new", "reviewing", "on_hold", "interview", "trial", "accepted", "rejected", "withdrawn")

#: Placeholders of the staff channel message (plus `{site_<key>}`).
STAFF_PLACEHOLDERS = frozenset(
    {
        "candidat",
        "pseudo",
        "member_id",
        "poste_principal",
        "postes_complementaires",
        "postes",
        "score",
        "statut",
        "date_entretien",
        "assigne",
        "envoyee_le",
        "responsables",
        "mentions",
        "ancien_staff",
        "lien",
    }
)

#: Placeholders of the candidate's DMs.
#: `{message}` is the optional personal word the staff adds when changing the status.
DM_PLACEHOLDERS = frozenset({"pseudo", "postes", "statut", "date_entretien", "message", "lien"})

#: Placeholders of the recruiting section of the information channel, and of its position lines.
INFO_PLACEHOLDERS = frozenset({"postes", "mis_a_jour"})
INFO_LINE_PLACEHOLDERS = frozenset({"poste", "places", "nombre"})
OPENINGS_PLACEHOLDERS = frozenset({"nombre"})

DEFAULT_STAFF_MESSAGE = """## 📝 Candidature au staff
{candidat}
**Poste principal :** {poste_principal}
**Postes complémentaires :** {postes_complementaires}
**Score :** {score}
**Statut :** {statut}
**Entretien :** {date_entretien}
{ancien_staff}
{responsables} {mentions}
[Ouvrir la fiche]({lien})"""

DEFAULT_STATUS_LABELS = {
    "new": "Nouvelle",
    "reviewing": "En examen",
    "on_hold": "En attente",
    "interview": "Entretien planifié",
    "trial": "Période d'essai",
    "accepted": "Acceptée",
    "rejected": "Refusée",
    "withdrawn": "Retirée par le candidat",
}

DEFAULT_STATUS_COLOURS = {
    "new": "#8a5cff",
    "reviewing": "#4f9cff",
    "on_hold": "#9696a0",
    "interview": "#ffb547",
    "trial": "#14b8a6",
    "accepted": "#3ddc97",
    "rejected": "#f87171",
    "withdrawn": "#6e6e78",
}

_DM_FOOTER = "\n-# Suis ta candidature sur {lien}"

DEFAULT_INFO_TEXT = """## Recrutement

Le serveur **Les Frères Poulain** recrute :
{postes}

- Recrutement sur Discord et Twitch selon le rôle

**Processus:**
- Candidature en ligne obligatoire
- Entretien vocal sur Discord pour les profils retenus

**https://kheops.stackrio.fr/recrutement**

Dernière mise à jour : {mis_a_jour}"""

DEFAULT_INFO_CLOSED_TEXT = """## Recrutement

Le serveur **Les Frères Poulain** ne recrute pas en ce moment.

Dernière mise à jour : {mis_a_jour}"""


def placeholders_in(template: str) -> set[str]:
    """Return the placeholder names used in a template."""
    return set(PLACEHOLDER_PATTERN.findall(template))


def _fill(template: str, values: dict[str, str]) -> str:
    """Replace known placeholders, leaving any other `{...}` as written."""
    return PLACEHOLDER_PATTERN.sub(lambda m: values.get(m.group(1), m.group(0)), template)


def _unknown(template: str, allowed: frozenset[str], where: str, *, site: bool = False) -> list[str]:
    return [
        f"{where}: unknown placeholder {{{name}}}"
        for name in sorted(placeholders_in(template) - allowed)
        if not (site and name.startswith(SITE_PLACEHOLDER_PREFIX))
    ]


class DmTemplates(BaseModel):
    """One DM per step: `received` when the application arrives, then one per status it moves to.

    An empty text sends no DM for that step.
    """

    received: str = Field(
        default=(
            "## Candidature reçue\nMerci {pseudo}, ta candidature au staff des Frères Poulain a bien été reçue. "
            + "Le staff va l'examiner et tu seras prévenu(e) ici à chaque étape."
            + _DM_FOOTER
        ),
        max_length=DM_TEMPLATE_MAX_LENGTH,
    )
    reviewing: str = Field(default="", max_length=DM_TEMPLATE_MAX_LENGTH)
    on_hold: str = Field(default="", max_length=DM_TEMPLATE_MAX_LENGTH)
    interview: str = Field(
        default=(
            "## Entretien planifié\nTa candidature avance : un entretien est prévu le {date_entretien}. "
            + "Un membre du staff te contactera sur Discord."
            + _DM_FOOTER
        ),
        max_length=DM_TEMPLATE_MAX_LENGTH,
    )
    trial: str = Field(
        default=(
            "## Période d'essai\nBonne nouvelle, ta candidature passe en période d'essai. "
            + "Le staff te donnera tous les détails."
            + _DM_FOOTER
        ),
        max_length=DM_TEMPLATE_MAX_LENGTH,
    )
    accepted: str = Field(
        default=(
            "## Candidature acceptée\nFélicitations, ta candidature a été acceptée. Bienvenue dans le staff !"
            + _DM_FOOTER
        ),
        max_length=DM_TEMPLATE_MAX_LENGTH,
    )
    rejected: str = Field(
        default=(
            "## Candidature non retenue\nTa candidature n'a pas été retenue cette fois. "
            + "Merci pour ton intérêt et le temps que tu y as consacré."
            + _DM_FOOTER
        ),
        max_length=DM_TEMPLATE_MAX_LENGTH,
    )
    withdrawn: str = Field(default="", max_length=DM_TEMPLATE_MAX_LENGTH)


class InfoTemplates(BaseModel):
    """The recruiting section of the information channel message (`informations` extension).

    `{postes}` is the list of open positions, one `position_line` each. `closed_text` replaces the
    section while recruitment is closed or no position is open; left empty, the section is hidden.
    """

    text: str = Field(default=DEFAULT_INFO_TEXT, min_length=1, max_length=INFO_TEMPLATE_MAX_LENGTH)
    closed_text: str = Field(default=DEFAULT_INFO_CLOSED_TEXT, max_length=INFO_TEMPLATE_MAX_LENGTH)
    #: A position with a number of openings.
    position_line: str = Field(default="- **{poste}** ({places})", min_length=1, max_length=LABEL_MAX_LENGTH)
    #: A position without a number of openings.
    position_line_no_count: str = Field(default="- **{poste}**", min_length=1, max_length=LABEL_MAX_LENGTH)
    #: `{places}` for one opening and for several.
    one_opening: str = Field(default="{nombre} poste", min_length=1, max_length=LABEL_MAX_LENGTH)
    many_openings: str = Field(default="{nombre} postes", min_length=1, max_length=LABEL_MAX_LENGTH)

    def errors(self) -> list[str]:
        """List the unknown placeholders of these templates."""
        return (
            _unknown(self.text, INFO_PLACEHOLDERS, "info.text")
            + _unknown(self.closed_text, INFO_PLACEHOLDERS, "info.closed_text")
            + _unknown(self.position_line, INFO_LINE_PLACEHOLDERS, "info.position_line")
            + _unknown(self.position_line_no_count, INFO_LINE_PLACEHOLDERS, "info.position_line_no_count")
            + _unknown(self.one_opening, OPENINGS_PLACEHOLDERS, "info.one_opening")
            + _unknown(self.many_openings, OPENINGS_PLACEHOLDERS, "info.many_openings")
        )

    def render(self, *, is_open: bool, positions: list[FormPosition], updated_at: str) -> str | None:
        """Render the section for the open positions, or `None` to hide it.

        Args:
            is_open: Whether applications are open.
            positions: The form's positions, in order. Closed ones are skipped.
            updated_at: The `{mis_a_jour}` text (a Discord timestamp).

        Returns:
            The section text, or `None` when recruitment is closed and `closed_text` is empty.

        """
        lines: list[str] = []
        for position in positions if is_open else []:
            if not position.is_open:
                continue
            if position.openings is None:
                lines.append(_fill(self.position_line_no_count, {"poste": position.name, "places": "", "nombre": ""}))
                continue
            label = self.one_opening if position.openings == 1 else self.many_openings
            places = _fill(label, {"nombre": str(position.openings)})
            lines.append(
                _fill(self.position_line, {"poste": position.name, "places": places, "nombre": str(position.openings)})
            )
        template = self.text if lines else self.closed_text
        if not template.strip():
            return None
        return _fill(template, {"postes": "\n".join(lines), "mis_a_jour": updated_at})


class RecruitmentTemplates(BaseModel):
    """The staff channel message, who it mentions, how statuses look, and the candidate's DMs."""

    staff_message: str = Field(default=DEFAULT_STAFF_MESSAGE, min_length=1, max_length=STAFF_TEMPLATE_MAX_LENGTH)
    #: Members mentioned on every application (the staff lead), on top of the positions' leads.
    staff_mention_ids: list[int] = Field(default_factory=list, max_length=MAX_STAFF_MENTIONS)
    #: Roles mentioned on every application. Only these roles can ping, never @everyone.
    staff_mention_role_ids: list[int] = Field(default_factory=list, max_length=MAX_STAFF_MENTIONS)
    #: Status names used in the staff message and the DMs (`{statut}`).
    status_labels: dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_STATUS_LABELS))
    #: Accent colour of the staff message for each status, `#rrggbb`.
    status_colours: dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_STATUS_COLOURS))
    #: Text of `{ancien_staff}` once an accepted candidate has left the staff.
    left_staff_label: str = Field(default="-# Ancien membre du staff", max_length=LABEL_MAX_LENGTH)
    #: Text used when there is no primary position or no secondary position.
    none_label: str = Field(default="Aucun", max_length=LABEL_MAX_LENGTH)
    #: Name of the score of the sections every candidate answers, in `{score}`.
    common_score_label: str = Field(default="Tronc commun", max_length=LABEL_MAX_LENGTH)
    dms: DmTemplates = Field(default_factory=DmTemplates)
    info: InfoTemplates = Field(default_factory=InfoTemplates)

    @model_validator(mode="after")
    def _check(self) -> Self:
        errors = _unknown(self.staff_message, STAFF_PLACEHOLDERS, "staff_message", site=True)
        errors += self.info.errors()
        for kind, template in self.dms.model_dump().items():
            errors += _unknown(template, DM_PLACEHOLDERS, f"dms.{kind}")
        for name, ids in (
            ("staff_mention_ids", self.staff_mention_ids),
            ("staff_mention_role_ids", self.staff_mention_role_ids),
        ):
            if len(set(ids)) != len(ids):
                errors.append(f"{name}: duplicate id")
        for name, mapping in (("status_labels", self.status_labels), ("status_colours", self.status_colours)):
            errors += [f"{name}: unknown status {key}" for key in sorted(set(mapping) - set(STATUS_KEYS))]
        errors += [f"status_labels.{k}: too long" for k, v in self.status_labels.items() if len(v) > LABEL_MAX_LENGTH]
        errors += [
            f"status_colours.{k}: expected #rrggbb"
            for k, v in self.status_colours.items()
            if not _COLOUR_PATTERN.match(v)
        ]
        if errors:
            raise ValueError("; ".join(errors))
        # A status left out keeps its default, so an older saved value never loses a label.
        self.status_labels = {**DEFAULT_STATUS_LABELS, **self.status_labels}
        self.status_colours = {**DEFAULT_STATUS_COLOURS, **self.status_colours}
        return self


class SiteValues(RootModel[dict[str, str]]):
    """Values the dashboard stores on an application, shown in the staff message as `{site_<key>}`."""

    root: dict[str, str] = Field(default_factory=dict, max_length=MAX_SITE_VALUES)

    @model_validator(mode="after")
    def _check(self) -> Self:
        errors = [
            f"site value {key}: key must match [a-z0-9_]{{1,40}}"
            for key in self.root
            if not SITE_KEY_PATTERN.match(key)
        ]
        errors += [
            f"site value {key}: too long" for key, value in self.root.items() if len(value) > SITE_VALUE_MAX_LENGTH
        ]
        if errors:
            raise ValueError("; ".join(errors))
        return self


__all__ = (
    "DEFAULT_INFO_CLOSED_TEXT",
    "DEFAULT_INFO_TEXT",
    "DEFAULT_STAFF_MESSAGE",
    "DEFAULT_STATUS_COLOURS",
    "DEFAULT_STATUS_LABELS",
    "DM_PLACEHOLDERS",
    "DM_TEMPLATE_MAX_LENGTH",
    "INFO_LINE_PLACEHOLDERS",
    "INFO_PLACEHOLDERS",
    "INFO_TEMPLATE_MAX_LENGTH",
    "LABEL_MAX_LENGTH",
    "MAX_SITE_VALUES",
    "MAX_STAFF_MENTIONS",
    "OPENINGS_PLACEHOLDERS",
    "PLACEHOLDER_PATTERN",
    "SITE_KEY_PATTERN",
    "SITE_PLACEHOLDER_PREFIX",
    "SITE_VALUE_MAX_LENGTH",
    "STAFF_PLACEHOLDERS",
    "STAFF_TEMPLATE_MAX_LENGTH",
    "STATUS_KEYS",
    "DmTemplates",
    "InfoTemplates",
    "RecruitmentTemplates",
    "SiteValues",
    "placeholders_in",
)
