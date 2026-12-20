# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""Pure recruitment rules (no DB, no Discord), shared by the HTTP routes and the tests."""

from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta

from src.database.models.recruitment_templates import PLACEHOLDER_PATTERN

from .schemas import (
    CHOICE_TYPES,
    TEXT_ANSWER_MAX_LENGTH,
    TEXT_TYPES,
    AnswerValue,
    ApplicationScores,
    EligibilityReason,
    FormPosition,
    FormQuestion,
    FormSection,
    FormSnapshot,
    QuestionType,
    RecruitmentForm,
    ScoreBucket,
)

#: Score bucket of the sections every candidate answers.
COMMON_SCORE_KEY = "common"


class FormValidationError(Exception):
    """The candidate's choices or answers don't fit the form. `errors` lists every problem found."""

    errors: list[str]

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


def choose_positions(
    form: RecruitmentForm,
    primary_id: str | None,
    secondary_ids: list[str],
    *,
    require_open: bool = True,
) -> tuple[FormPosition | None, list[FormPosition]]:
    """Resolve and check the positions a candidate picked.

    Args:
        form: The current form.
        primary_id: The main position, `None` when the candidate only wants secondary ones.
        secondary_ids: Additional positions, in the order picked.
        require_open: Reject closed positions (off for imported applications).

    Raises:
        FormValidationError: On an unknown, closed, duplicated or misused position, or no position at all.

    """
    by_id = {position.id: position for position in form.positions}
    errors: list[str] = []
    primary = None
    if primary_id is not None:
        primary = by_id.get(primary_id)
        if primary is None:
            errors.append(f"unknown position {primary_id}")
        elif not primary.allow_primary:
            errors.append(f"position {primary_id} can't be chosen as primary")
        elif require_open and not primary.is_open:
            errors.append(f"position {primary_id} is closed")
    secondaries: list[FormPosition] = []
    if len(set(secondary_ids)) != len(secondary_ids) or (primary_id is not None and primary_id in secondary_ids):
        errors.append("a position can only be chosen once")
    for position_id in secondary_ids:
        position = by_id.get(position_id)
        if position is None:
            errors.append(f"unknown position {position_id}")
        elif not position.allow_secondary:
            errors.append(f"position {position_id} can't be chosen as secondary")
        elif require_open and not position.is_open:
            errors.append(f"position {position_id} is closed")
        else:
            secondaries.append(position)
    if primary_id is None and not secondary_ids:
        errors.append("at least one position must be chosen")
    if errors:
        raise FormValidationError(errors)
    return primary, secondaries


def visible_sections(form: RecruitmentForm, position_ids: set[str]) -> list[FormSection]:
    """Sections shown to a candidate: the common ones plus those of the chosen positions, in form order."""
    return [section for section in form.sections if section.position_id is None or section.position_id in position_ids]


def _check_text(question: FormQuestion, value: AnswerValue, *, strict: bool) -> tuple[str | None, str | None]:
    if not isinstance(value, str):
        return None, f"question {question.id}: expected text"
    text = value.strip()
    limit = question.max_length or TEXT_ANSWER_MAX_LENGTH
    if len(text) > limit:
        return None, f"question {question.id}: at most {limit} characters"
    if strict and text and question.min_length is not None and len(text) < question.min_length:
        return None, f"question {question.id}: at least {question.min_length} characters"
    return (text or None), None


def _check_choice(question: FormQuestion, value: AnswerValue) -> tuple[str | list[str] | None, str | None]:
    known = {option.id for option in question.options}
    if question.type == QuestionType.SINGLE_CHOICE:
        if not isinstance(value, str) or value not in known:
            return None, f"question {question.id}: expected one of its option ids"
        return value, None
    if not isinstance(value, list) or not all(item in known for item in value):
        return None, f"question {question.id}: expected a list of its option ids"
    # Keep the form's option order and drop duplicates, so the answer reads the same as the form.
    picked = set(value)
    ordered = [option.id for option in question.options if option.id in picked]
    return (ordered or None), None


def _check_rating(question: FormQuestion, value: AnswerValue) -> tuple[int | None, str | None]:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= question.rating_max:
        return None, f"question {question.id}: expected a rating from 1 to {question.rating_max}"
    return value, None


def clean_answers(
    sections: list[FormSection], answers: dict[str, AnswerValue], *, strict: bool = True
) -> dict[str, AnswerValue]:
    """Check answers against the visible sections and return them normalized (blank answers dropped).

    Args:
        sections: The sections shown to the candidate.
        answers: Answers keyed by question id.
        strict: Enforce required questions and minimum lengths (off for imported applications,
            whose old form had no such guarantee).

    Raises:
        FormValidationError: On an answer to an unknown or hidden question, a wrong value, or a
            missing required answer.

    """
    questions = {question.id: question for section in sections for question in section.questions}
    errors = [
        f"question {question_id}: not part of this form" for question_id in answers if question_id not in questions
    ]
    cleaned: dict[str, AnswerValue] = {}
    for question_id, question in questions.items():
        value = answers.get(question_id)
        clean: AnswerValue | None = None
        error = None
        if value is not None:
            if question.type in TEXT_TYPES:
                clean, error = _check_text(question, value, strict=strict)
            elif question.type in CHOICE_TYPES:
                clean, error = _check_choice(question, value)
            else:
                clean, error = _check_rating(question, value)
        if error is not None:
            errors.append(error)
        elif clean is not None:
            cleaned[question_id] = clean
        elif strict and question.required:
            errors.append(f"question {question_id}: an answer is required")
    if errors:
        raise FormValidationError(errors)
    return cleaned


def question_score(question: FormQuestion, answer: AnswerValue | None) -> tuple[int, int] | None:
    """Points earned and maximum for one question, `None` when the question isn't scored.

    A choice question is scored when at least one of its options is marked expected (`score` 1).
    Single choice: 1 point for an expected option. Multiple choice: +1 per expected option ticked,
    -1 per option to avoid ticked, never below 0, out of the number of expected options.
    """
    if question.type not in CHOICE_TYPES:
        return None
    scores = {option.id: option.score for option in question.options}
    expected = sum(1 for score in scores.values() if score == 1)
    if expected == 0:
        return None
    if question.type == QuestionType.SINGLE_CHOICE:
        return (1 if isinstance(answer, str) and scores.get(answer) == 1 else 0), 1
    picked = answer if isinstance(answer, list) else []
    points = sum(scores.get(option_id, 0) for option_id in picked)
    return max(0, min(points, expected)), expected


def score_sections(sections: list[FormSection], answers: dict[str, AnswerValue]) -> ApplicationScores:
    """Total score per position (common sections under `COMMON_SCORE_KEY`), unscored buckets left out."""
    totals: dict[str, ScoreBucket] = {}
    for section in sections:
        key = section.position_id or COMMON_SCORE_KEY
        for question in section.questions:
            result = question_score(question, answers.get(question.id))
            if result is None:
                continue
            bucket = totals.setdefault(key, ScoreBucket(score=0, max=0))
            bucket.score += result[0]
            bucket.max += result[1]
    return ApplicationScores(totals)


def build_snapshot(positions: list[FormPosition], sections: list[FormSection]) -> FormSnapshot:
    """Freeze the part of the form a candidate answered, to store it in their application."""
    return FormSnapshot(positions=positions, sections=sections)


def eligible_from(joined_at: datetime | None, min_membership_days: int) -> datetime | None:
    """When a member reaches the minimum membership, `None` if they never joined."""
    if joined_at is None:
        return None
    return joined_at + timedelta(days=min_membership_days)


def eligibility_reasons(
    *,
    is_open: bool,
    has_open_position: bool,
    joined_at: datetime | None,
    min_membership_days: int,
    has_active_application: bool,
    now: datetime,
) -> list[EligibilityReason]:
    """Everything currently preventing a member from applying (empty list = may apply)."""
    reasons: list[EligibilityReason] = []
    if not is_open:
        reasons.append(EligibilityReason.CLOSED)
    elif not has_open_position:
        reasons.append(EligibilityReason.NO_OPEN_POSITION)
    threshold = eligible_from(joined_at, min_membership_days)
    if threshold is None:
        reasons.append(EligibilityReason.NOT_MEMBER)
    elif threshold > now:
        reasons.append(EligibilityReason.TOO_RECENT)
    if has_active_application:
        reasons.append(EligibilityReason.ACTIVE_APPLICATION)
    return reasons


def render_template(template: str, values: Mapping[str, str]) -> str:
    """Fill a message template, dropping each line whose placeholders all come out empty.

    Unknown placeholders are left as they are (templates are checked on save, this only guards
    against a template saved before a placeholder was renamed).
    """
    lines: list[str] = []
    for line in template.splitlines():
        names = PLACEHOLDER_PATTERN.findall(line)
        if names and all(name in values and not values[name].strip() for name in names):
            continue
        rendered = PLACEHOLDER_PATTERN.sub(lambda m: values.get(m.group(1), m.group(0)), line)
        lines.append(rendered.rstrip())
    return "\n".join(lines).strip()


def lead_ids_for(form: RecruitmentForm, position_ids: Iterable[str]) -> list[int]:
    """Leads of the given positions, in position order and without duplicates."""
    wanted = set(position_ids)
    leads: list[int] = []
    for position in form.positions:
        if position.id in wanted:
            leads += [lead for lead in position.lead_ids if lead not in leads]
    return leads


__all__ = (
    "COMMON_SCORE_KEY",
    "FormValidationError",
    "build_snapshot",
    "choose_positions",
    "clean_answers",
    "eligibility_reasons",
    "eligible_from",
    "lead_ids_for",
    "question_score",
    "render_template",
    "score_sections",
    "visible_sections",
)
