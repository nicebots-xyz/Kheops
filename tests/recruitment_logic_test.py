# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from src.database.models import ApplicationStatus
from src.database.models.recruitment_form import FormPosition
from src.database.models.recruitment_templates import STATUS_KEYS, InfoTemplates, RecruitmentTemplates
from src.extensions.recruitment.logic import (
    COMMON_SCORE_KEY,
    FormValidationError,
    choose_positions,
    clean_answers,
    eligibility_reasons,
    lead_ids_for,
    question_score,
    render_template,
    score_sections,
    visible_sections,
)
from src.extensions.recruitment.schemas import EligibilityReason, FormQuestion, RecruitmentForm


def _form() -> RecruitmentForm:
    return RecruitmentForm.model_validate(
        {
            "positions": [
                {"id": "modo", "name": "Modérateur", "allow_secondary": False},
                {"id": "twitch", "name": "Modérateur Twitch", "allow_primary": False},
                {"id": "tech", "name": "Technique", "is_open": False},
            ],
            "sections": [
                {
                    "id": "start",
                    "title": "Début",
                    "questions": [
                        {"id": "why", "type": "long_text", "label": "Pourquoi ?", "min_length": 30},
                        {"id": "nick", "type": "short_text", "label": "Pseudo Twitch", "required": False},
                    ],
                },
                {
                    "id": "s-modo",
                    "title": "Modération",
                    "position_id": "modo",
                    "questions": [
                        {
                            "id": "insult",
                            "type": "multi_choice",
                            "label": "Insulte",
                            "options": [
                                {"id": "sanction", "label": "Sanction adaptée", "score": 1},
                                {"id": "rules", "label": "Rappel du règlement", "score": 1},
                                {"id": "ban", "label": "Ban direct", "score": -1},
                                {"id": "delete", "label": "Supprimer", "score": 0},
                            ],
                        },
                        {
                            "id": "tools",
                            "type": "single_choice",
                            "label": "Outils",
                            "options": [{"id": "yes", "label": "Oui"}, {"id": "no", "label": "Non"}],
                        },
                    ],
                },
                {
                    "id": "s-twitch",
                    "title": "Twitch",
                    "position_id": "twitch",
                    "questions": [
                        {
                            "id": "live",
                            "type": "single_choice",
                            "label": "Déjà modéré ?",
                            "options": [{"id": "yes", "label": "Oui", "score": 1}, {"id": "no", "label": "Non"}],
                        }
                    ],
                },
                {
                    "id": "end",
                    "title": "Fin",
                    "questions": [{"id": "rating", "type": "rating", "label": "Note", "rating_max": 5}],
                },
            ],
        }
    )


WHY = "Je veux aider la communauté à rester agréable."


def test_form_rejects_unknown_position_and_duplicate_ids() -> None:
    with pytest.raises(ValidationError):
        RecruitmentForm.model_validate({"sections": [{"id": "a", "title": "A", "position_id": "nope"}]})
    with pytest.raises(ValidationError):
        RecruitmentForm.model_validate(
            {
                "sections": [
                    {"id": "a", "title": "A", "questions": [{"id": "q", "type": "short_text", "label": "Q"}]},
                    {"id": "b", "title": "B", "questions": [{"id": "q", "type": "short_text", "label": "Q"}]},
                ]
            }
        )


def test_choice_question_needs_two_options() -> None:
    with pytest.raises(ValidationError):
        FormQuestion.model_validate(
            {"id": "q", "type": "single_choice", "label": "Q", "options": [{"id": "a", "label": "A"}]}
        )


def test_choose_positions() -> None:
    form = _form()
    primary, secondaries = choose_positions(form, "modo", ["twitch"])
    assert primary is not None
    assert primary.id == "modo"
    assert [p.id for p in secondaries] == ["twitch"]

    with pytest.raises(FormValidationError):
        choose_positions(form, None, [])
    with pytest.raises(FormValidationError):
        choose_positions(form, "twitch", [])  # secondary only
    with pytest.raises(FormValidationError):
        choose_positions(form, "modo", ["modo"])
    with pytest.raises(FormValidationError):
        choose_positions(form, "tech", [])  # closed
    primary, _ = choose_positions(form, "tech", [], require_open=False)
    assert primary is not None


def test_visible_sections_follow_form_order() -> None:
    sections = visible_sections(_form(), {"twitch"})
    assert [s.id for s in sections] == ["start", "s-twitch", "end"]


def test_clean_answers_checks_and_normalizes() -> None:
    sections = visible_sections(_form(), {"modo"})
    cleaned = clean_answers(
        sections,
        {"why": f"  {WHY}  ", "nick": "   ", "insult": ["ban", "sanction", "sanction"], "tools": "yes", "rating": 4},
    )
    assert cleaned == {"why": WHY, "insult": ["sanction", "ban"], "tools": "yes", "rating": 4}


@pytest.mark.parametrize(
    "answers",
    [
        {"why": "trop court", "insult": ["sanction"], "tools": "yes", "rating": 4},
        {"why": WHY, "insult": ["sanction"], "tools": "maybe", "rating": 4},
        {"why": WHY, "insult": ["sanction"], "tools": "yes", "rating": 9},
        {"why": WHY, "insult": [], "tools": "yes", "rating": 4},
        {"why": WHY, "insult": ["sanction"], "tools": "yes", "rating": 4, "live": "yes"},  # hidden question
    ],
)
def test_clean_answers_rejects(answers: dict[str, object]) -> None:
    with pytest.raises(FormValidationError):
        clean_answers(visible_sections(_form(), {"modo"}), answers)  # pyright: ignore[reportArgumentType]


def test_clean_answers_lenient_for_imports() -> None:
    sections = visible_sections(_form(), {"modo"})
    assert clean_answers(sections, {"why": "court"}, strict=False) == {"why": "court"}


def test_question_score() -> None:
    question = _form().sections[1].questions[0]
    assert question_score(question, ["sanction", "rules"]) == (2, 2)
    assert question_score(question, ["sanction", "ban"]) == (0, 2)
    assert question_score(question, ["ban"]) == (0, 2)  # never below zero
    assert question_score(question, ["sanction", "delete"]) == (1, 2)
    assert question_score(_form().sections[1].questions[1], "yes") is None  # no expected option


def test_score_sections_groups_by_position() -> None:
    form = _form()
    sections = visible_sections(form, {"modo", "twitch"})
    scores = score_sections(sections, {"insult": ["sanction", "rules", "ban"], "live": "yes"})
    assert scores.model_dump() == {"modo": {"score": 1, "max": 2}, "twitch": {"score": 1, "max": 1}}
    assert COMMON_SCORE_KEY not in scores.root


def test_eligibility_reasons() -> None:
    now = datetime(2026, 12, 19, tzinfo=UTC)
    base = {
        "is_open": True,
        "has_open_position": True,
        "min_membership_days": 30,
        "has_active_application": False,
        "now": now,
    }
    assert eligibility_reasons(joined_at=now - timedelta(days=31), **base) == []  # pyright: ignore[reportArgumentType]
    assert eligibility_reasons(joined_at=now - timedelta(days=3), **base) == [EligibilityReason.TOO_RECENT]  # pyright: ignore[reportArgumentType]
    assert eligibility_reasons(joined_at=None, **base) == [EligibilityReason.NOT_MEMBER]  # pyright: ignore[reportArgumentType]
    closed = {**base, "is_open": False, "has_active_application": True}
    assert eligibility_reasons(joined_at=now - timedelta(days=99), **closed) == [  # pyright: ignore[reportArgumentType]
        EligibilityReason.CLOSED,
        EligibilityReason.ACTIVE_APPLICATION,
    ]


def test_render_template_drops_empty_lines() -> None:
    template = "Titre {a}\nScore : {b}\n{c} {d}\nReste {inconnu}\nFin"
    text = render_template(template, {"a": "x", "b": "", "c": "", "d": ""})
    assert text == "Titre x\nReste {inconnu}\nFin"


def test_lead_ids_for_keeps_order_without_duplicates() -> None:
    form = RecruitmentForm.model_validate(
        {
            "positions": [
                {"id": "a", "name": "A", "lead_ids": [1, 2]},
                {"id": "b", "name": "B", "lead_ids": [2, 3]},
                {"id": "c", "name": "C", "lead_ids": [4]},
            ]
        }
    )
    assert lead_ids_for(form, ["b", "a"]) == [1, 2, 3]


def test_templates_validation() -> None:
    assert set(STATUS_KEYS) == {status.value for status in ApplicationStatus}
    templates = RecruitmentTemplates.model_validate({"staff_message": "{site_avis} {statut}"})
    assert templates.status_labels["accepted"] == "Acceptée"
    for bad in (
        {"staff_message": "{nope}"},
        {"dms": {"accepted": "{site_avis}"}},
        {"status_colours": {"new": "violet"}},
        {"status_labels": {"unknown": "x"}},
        {"staff_mention_ids": [1, 1]},
        {"info": {"text": "{lien}"}},
        {"info": {"position_line": "{statut}"}},
    ):
        with pytest.raises(ValidationError):
            RecruitmentTemplates.model_validate(bad)


def test_info_section_lists_open_positions() -> None:
    templates = InfoTemplates(text="Recrute :\n{postes}\n{mis_a_jour}", closed_text="Fermé {mis_a_jour}")
    positions = [
        FormPosition(id="mod", name="Modérateur", openings=5),
        FormPosition(id="anim", name="Animateur", openings=1),
        FormPosition(id="dev", name="Développeur"),
        FormPosition(id="hm", name="Happy Manager", openings=3, is_open=False),
    ]
    assert templates.render(is_open=True, positions=positions, updated_at="hier") == (
        "Recrute :\n- **Modérateur** (5 postes)\n- **Animateur** (1 poste)\n- **Développeur**\nhier"
    )
    assert templates.render(is_open=False, positions=positions, updated_at="hier") == "Fermé hier"
    assert templates.render(is_open=True, positions=positions[3:], updated_at="hier") == "Fermé hier"
    hidden = InfoTemplates(closed_text="")
    assert hidden.render(is_open=False, positions=positions, updated_at="hier") is None
    with pytest.raises(ValidationError):
        FormPosition(id="mod", name="Modérateur", openings=0)
