# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""Pydantic models of the recruitment form, stored as validated JSON on the recruitment tables.

They live next to the Tortoise models (and not in the extension) because `PydanticJSONField`
needs them to load and save `RecruitmentSettings.form` and the application's snapshot, answers
and scores.
"""

from enum import StrEnum
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, RootModel, model_validator

ID_MAX_LENGTH = 64
MAX_POSITIONS = 20
MAX_SECTIONS = 50
MAX_QUESTIONS_PER_SECTION = 50
MAX_OPTIONS_PER_QUESTION = 25
MAX_IMAGES_PER_QUESTION = 5
TEXT_ANSWER_MAX_LENGTH = 4000
MIN_CHOICE_OPTIONS = 2
MAX_LEADS_PER_POSITION = 10
MAX_OPENINGS = 99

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
    #: Members in charge of this position, mentioned in the staff message of its applications.
    lead_ids: list[int] = Field(default_factory=list, max_length=MAX_LEADS_PER_POSITION)
    #: How many people are sought, shown in the information channel. `None` shows the position without a count.
    openings: int | None = Field(default=None, ge=1, le=MAX_OPENINGS)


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


class FormSnapshot(BaseModel):
    """The positions and sections a candidate answered, frozen into their application."""

    positions: list[FormPosition] = Field(default_factory=list)
    sections: list[FormSection] = Field(default_factory=list)


class ApplicationAnswers(RootModel[dict[str, AnswerValue]]):
    """A candidate's answers, keyed by question id (blank answers are never stored)."""

    root: dict[str, AnswerValue] = Field(default_factory=dict)


class ScoreBucket(BaseModel):
    score: int
    max: int


class ApplicationScores(RootModel[dict[str, ScoreBucket]]):
    """Points earned and maximum, per position id (`"common"` for the shared sections)."""

    root: dict[str, ScoreBucket] = Field(default_factory=dict)


__all__ = (
    "CHOICE_TYPES",
    "ID_MAX_LENGTH",
    "MAX_LEADS_PER_POSITION",
    "MAX_OPENINGS",
    "TEXT_ANSWER_MAX_LENGTH",
    "TEXT_TYPES",
    "AnswerValue",
    "ApplicationAnswers",
    "ApplicationScores",
    "FormId",
    "FormOption",
    "FormPosition",
    "FormQuestion",
    "FormSection",
    "FormSnapshot",
    "QuestionType",
    "RecruitmentForm",
    "ScoreBucket",
)
