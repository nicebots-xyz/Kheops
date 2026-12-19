# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""Pydantic models for the recruitment form and its dashboard API routes."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from src.database.models import (
    DECLARED_TENURE_MAX_LENGTH_RECRUITMENT,
    EVENT_REASON_MAX_LENGTH_RECRUITMENT,
    INTRO_MAX_LENGTH_RECRUITMENT,
    MEMBER_NAME_MAX_LENGTH_RECRUITMENT,
    NOTE_MAX_LENGTH_RECRUITMENT,
    ApplicationEventKind,
    ApplicationStatus,
)

ID_MAX_LENGTH = 64
MAX_POSITIONS = 20
MAX_SECTIONS = 50
MAX_QUESTIONS_PER_SECTION = 50
MAX_OPTIONS_PER_QUESTION = 25
MAX_IMAGES_PER_QUESTION = 5
TEXT_ANSWER_MAX_LENGTH = 4000
MIN_CHOICE_OPTIONS = 2

#: An identifier chosen by the editor (letters, digits, `-` and `_`), stable across form edits.
FormId = Annotated[str, Field(min_length=1, max_length=ID_MAX_LENGTH, pattern=r"^[A-Za-z0-9_-]+$")]


class QuestionType(StrEnum):
    SHORT_TEXT = "short_text"
    LONG_TEXT = "long_text"
    SINGLE_CHOICE = "single_choice"
    MULTI_CHOICE = "multi_choice"
    RATING = "rating"


CHOICE_TYPES = frozenset({QuestionType.SINGLE_CHOICE, QuestionType.MULTI_CHOICE})
TEXT_TYPES = frozenset({QuestionType.SHORT_TEXT, QuestionType.LONG_TEXT})


class FormOption(BaseModel):
    id: FormId
    label: str = Field(min_length=1, max_length=300)
    #: 1 = expected answer, -1 = answer to avoid, 0 = neutral. Only ever shown to the staff.
    score: Literal[-1, 0, 1] = 0


class FormQuestion(BaseModel):
    id: FormId
    type: QuestionType
    label: str = Field(min_length=1, max_length=1000)
    description: str = Field(default="", max_length=2000)
    required: bool = True
    min_length: int | None = Field(default=None, ge=0, le=TEXT_ANSWER_MAX_LENGTH)
    max_length: int | None = Field(default=None, ge=1, le=TEXT_ANSWER_MAX_LENGTH)
    rating_max: int = Field(default=5, ge=2, le=10)
    image_ids: list[UUID] = Field(default_factory=list, max_length=MAX_IMAGES_PER_QUESTION)
    options: list[FormOption] = Field(default_factory=list, max_length=MAX_OPTIONS_PER_QUESTION)

    @model_validator(mode="after")
    def _check_shape(self) -> Self:
        if self.type in CHOICE_TYPES:
            if len(self.options) < MIN_CHOICE_OPTIONS:
                raise ValueError(f"question {self.id}: a choice question needs at least {MIN_CHOICE_OPTIONS} options")
            ids = [option.id for option in self.options]
            if len(set(ids)) != len(ids):
                raise ValueError(f"question {self.id}: option ids must be unique")
        elif self.options:
            raise ValueError(f"question {self.id}: only choice questions have options")
        if self.min_length is not None and self.max_length is not None and self.min_length > self.max_length:
            raise ValueError(f"question {self.id}: min_length must not exceed max_length")
        return self


class FormSection(BaseModel):
    id: FormId
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    #: `None` for a section every candidate answers, otherwise shown only to candidates who picked
    #: this position (as primary or secondary).
    position_id: FormId | None = None
    questions: list[FormQuestion] = Field(default_factory=list, max_length=MAX_QUESTIONS_PER_SECTION)


class FormPosition(BaseModel):
    id: FormId
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)
    is_open: bool = True
    allow_primary: bool = True
    allow_secondary: bool = True


class RecruitmentForm(BaseModel):
    """The whole form. Sections are shown in list order, filtered to the chosen positions."""

    positions: list[FormPosition] = Field(default_factory=list, max_length=MAX_POSITIONS)
    sections: list[FormSection] = Field(default_factory=list, max_length=MAX_SECTIONS)

    @model_validator(mode="after")
    def _check_references(self) -> Self:
        position_ids = [position.id for position in self.positions]
        if len(set(position_ids)) != len(position_ids):
            raise ValueError("position ids must be unique")
        section_ids = [section.id for section in self.sections]
        if len(set(section_ids)) != len(section_ids):
            raise ValueError("section ids must be unique")
        question_ids = [question.id for section in self.sections for question in section.questions]
        if len(set(question_ids)) != len(question_ids):
            raise ValueError("question ids must be unique across the whole form")
        known = set(position_ids)
        for section in self.sections:
            if section.position_id is not None and section.position_id not in known:
                raise ValueError(f"section {section.id}: unknown position {section.position_id}")
        return self


AnswerValue = str | list[str] | int
#: Points earned and maximum, per position id (or `"common"`).
Scores = dict[str, dict[str, int]]


class FormSnapshot(BaseModel):
    """The positions and sections a candidate answered, frozen into their application."""

    positions: list[FormPosition] = Field(default_factory=list)
    sections: list[FormSection] = Field(default_factory=list)


class _NotBlank(BaseModel):
    @staticmethod
    def _strip_required(value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped


# --- Settings ---


class SettingsResponse(BaseModel):
    is_open: bool
    staff_channel_id: int | None
    min_membership_days: int
    dm_enabled: bool
    intro: str
    form: RecruitmentForm
    updated_at: datetime


class SettingsUpdateRequest(BaseModel):
    is_open: bool
    staff_channel_id: int | None
    min_membership_days: int = Field(ge=0, le=3650)
    dm_enabled: bool
    intro: str = Field(default="", max_length=INTRO_MAX_LENGTH_RECRUITMENT)


class ImageResponse(BaseModel):
    id: UUID
    filename: str


class EligibilityReason(StrEnum):
    CLOSED = "closed"
    NOT_MEMBER = "not_member"
    TOO_RECENT = "too_recent"
    ACTIVE_APPLICATION = "active_application"
    NO_OPEN_POSITION = "no_open_position"


class EligibilityResponse(BaseModel):
    eligible: bool
    reasons: list[EligibilityReason]
    joined_at: datetime | None
    min_membership_days: int
    #: When the candidate becomes eligible if `too_recent` is the only obstacle.
    eligible_from: datetime | None
    active_application_id: UUID | None


# --- Applications ---


class _ApplicationContent(_NotBlank):
    member_id: int
    member_name: str = Field(min_length=1, max_length=MEMBER_NAME_MAX_LENGTH_RECRUITMENT)
    primary_position_id: str | None = None
    secondary_position_ids: list[str] = Field(default_factory=list, max_length=MAX_POSITIONS)
    answers: dict[str, AnswerValue] = Field(default_factory=dict)

    @field_validator("member_name")
    @classmethod
    def _name_not_blank(cls, value: str) -> str:
        return cls._strip_required(value)


class ApplicationSubmitRequest(_ApplicationContent):
    age_attested: bool


class ApplicationImportRequest(_ApplicationContent):
    """An application brought over from the previous Google Form, with its reconstructed status."""

    actor_id: int
    status: ApplicationStatus
    submitted_at: datetime
    declared_tenure: str | None = Field(default=None, max_length=DECLARED_TENURE_MAX_LENGTH_RECRUITMENT)
    note: str | None = Field(default=None, max_length=NOTE_MAX_LENGTH_RECRUITMENT)
    left_staff: bool = False
    left_staff_at: datetime | None = None


class PositionRef(BaseModel):
    id: str
    name: str


class ApplicationSummary(BaseModel):
    id: UUID
    member_id: int
    member_name: str
    status: ApplicationStatus
    primary_position: PositionRef | None
    secondary_positions: list[PositionRef]
    scores: Scores
    assigned_to_id: int | None
    interview_at: datetime | None
    left_staff: bool
    left_staff_at: datetime | None
    imported: bool
    submitted_at: datetime
    updated_at: datetime


class EventResponse(BaseModel):
    id: UUID
    kind: ApplicationEventKind
    actor_id: int | None
    data: dict[str, str | None]
    created_at: datetime


class NoteResponse(BaseModel):
    id: UUID
    author_id: int
    content: str
    created_at: datetime


class ApplicationDetail(ApplicationSummary):
    form_snapshot: FormSnapshot
    answers: dict[str, AnswerValue]
    age_attested: bool
    declared_tenure: str | None
    events: list[EventResponse]
    notes: list[NoteResponse]


class StatusUpdateRequest(BaseModel):
    actor_id: int
    status: ApplicationStatus
    interview_at: datetime | None = None
    reason: str | None = Field(default=None, max_length=EVENT_REASON_MAX_LENGTH_RECRUITMENT)
    #: Send the candidate the DM matching the new status (when DMs are enabled in the settings).
    notify: bool = True


class AssignRequest(BaseModel):
    actor_id: int
    assigned_to_id: int | None


class NoteCreateRequest(_NotBlank):
    author_id: int
    content: str = Field(min_length=1, max_length=NOTE_MAX_LENGTH_RECRUITMENT)

    @field_validator("content")
    @classmethod
    def _content_not_blank(cls, value: str) -> str:
        return cls._strip_required(value)


class WithdrawRequest(BaseModel):
    member_id: int


class LeftStaffRequest(BaseModel):
    actor_id: int
    left_at: datetime | None = None
    reason: str | None = Field(default=None, max_length=EVENT_REASON_MAX_LENGTH_RECRUITMENT)


__all__ = (
    "CHOICE_TYPES",
    "TEXT_ANSWER_MAX_LENGTH",
    "TEXT_TYPES",
    "AnswerValue",
    "ApplicationDetail",
    "ApplicationImportRequest",
    "ApplicationSubmitRequest",
    "ApplicationSummary",
    "AssignRequest",
    "EligibilityReason",
    "EligibilityResponse",
    "EventResponse",
    "FormOption",
    "FormPosition",
    "FormQuestion",
    "FormSection",
    "FormSnapshot",
    "ImageResponse",
    "LeftStaffRequest",
    "NoteCreateRequest",
    "NoteResponse",
    "PositionRef",
    "QuestionType",
    "RecruitmentForm",
    "Scores",
    "SettingsResponse",
    "SettingsUpdateRequest",
    "StatusUpdateRequest",
    "WithdrawRequest",
)
