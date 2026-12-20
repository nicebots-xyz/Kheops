# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""Pydantic models for the recruitment form and its dashboard API routes."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from src.database.models import (
    DECLARED_TENURE_MAX_LENGTH_RECRUITMENT,
    EVENT_REASON_MAX_LENGTH_RECRUITMENT,
    INTRO_MAX_LENGTH_RECRUITMENT,
    MEMBER_NAME_MAX_LENGTH_RECRUITMENT,
    NOTE_MAX_LENGTH_RECRUITMENT,
    ApplicationEventKind,
    ApplicationStatus,
)
from src.database.models.recruitment_form import (
    CHOICE_TYPES,
    TEXT_ANSWER_MAX_LENGTH,
    TEXT_TYPES,
    AnswerValue,
    ApplicationAnswers,
    ApplicationScores,
    FormOption,
    FormPosition,
    FormQuestion,
    FormSection,
    FormSnapshot,
    QuestionType,
    RecruitmentForm,
    ScoreBucket,
)
from src.database.models.recruitment_templates import (
    DM_TEMPLATE_MAX_LENGTH,
    STAFF_TEMPLATE_MAX_LENGTH,
    RecruitmentTemplates,
    SiteValues,
)

MAX_POSITIONS = 20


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
    templates: RecruitmentTemplates
    updated_at: datetime
    #: After a change: how updating the information message went (`informations` extension's `RefreshResult`).
    info_message: str | None = None


class TemplatesPreviewRequest(BaseModel):
    """Templates to try out (not saved) on an application, the most recent one by default."""

    templates: RecruitmentTemplates
    application_id: UUID | None = None


class TemplatesPreviewResponse(BaseModel):
    application_id: UUID
    staff_message: str
    #: Rendered DM per step, `None` when that step sends no DM.
    dms: dict[str, str | None]
    #: The recruiting section of the information message, `None` when it is hidden.
    info: str | None = None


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
    scores: dict[str, ScoreBucket]
    assigned_to_id: int | None
    interview_at: datetime | None
    left_staff: bool
    left_staff_at: datetime | None
    imported: bool
    #: Values the dashboard keeps on the application (`{site_<key>}` in the staff message).
    site_values: dict[str, str]
    staff_channel_id: int | None
    staff_message_id: int | None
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
    #: Personal word for the candidate, `{message}` in the DM (unlike `reason`, which stays staff-only).
    candidate_message: str | None = Field(default=None, max_length=EVENT_REASON_MAX_LENGTH_RECRUITMENT)


class SiteValuesRequest(BaseModel):
    """Replace every value the dashboard keeps on an application."""

    values: SiteValues


class DirectMessageRequest(_NotBlank):
    """A free DM from the staff to the candidate, recorded in the application's history."""

    actor_id: int
    content: str = Field(min_length=1, max_length=DM_TEMPLATE_MAX_LENGTH)

    @field_validator("content")
    @classmethod
    def _content_not_blank(cls, value: str) -> str:
        return cls._strip_required(value)


class DirectMessageResponse(BaseModel):
    sent: bool


class SiteEventRequest(BaseModel):
    """An event the dashboard records in the application's history (`type` is its own name for it)."""

    actor_id: int | None
    type: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9_]+$")
    data: dict[str, str | None] = Field(default_factory=dict, max_length=20)


class StaffMessageRequest(_NotBlank):
    """A free message the dashboard posts in the staff channel (reminders, summaries...)."""

    content: str = Field(min_length=1, max_length=STAFF_TEMPLATE_MAX_LENGTH)
    colour: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")

    @field_validator("content")
    @classmethod
    def _content_not_blank(cls, value: str) -> str:
        return cls._strip_required(value)


class StaffMessageResponse(BaseModel):
    message_id: int | None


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
    "ApplicationAnswers",
    "ApplicationDetail",
    "ApplicationImportRequest",
    "ApplicationScores",
    "ApplicationSubmitRequest",
    "ApplicationSummary",
    "AssignRequest",
    "DirectMessageRequest",
    "DirectMessageResponse",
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
    "RecruitmentTemplates",
    "ScoreBucket",
    "SettingsResponse",
    "SettingsUpdateRequest",
    "SiteEventRequest",
    "SiteValues",
    "SiteValuesRequest",
    "StaffMessageRequest",
    "StaffMessageResponse",
    "StatusUpdateRequest",
    "TemplatesPreviewRequest",
    "TemplatesPreviewResponse",
    "WithdrawRequest",
)
