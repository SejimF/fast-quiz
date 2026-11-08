from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, Field, RootModel, StringConstraints, model_validator

from app.modules.questions.schemas import QuestionWithAnswers

# Limits not given by the spec are recorded in docs/decisions.md.
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
DefaultTimeLimit = Annotated[int, Field(ge=5, le=300)]

MAX_QUIZ_QUESTIONS = 200


class QuizCreate(BaseModel):
    title: Title
    description: Description | None = None
    default_time_limit_sec: DefaultTimeLimit = 30
    shuffle_questions: bool = False
    shuffle_options: bool = True


class QuizUpdate(BaseModel):
    """Partial update: only fields present in the body change."""

    title: Title | None = None
    description: Description | None = None
    default_time_limit_sec: DefaultTimeLimit | None = None
    shuffle_questions: bool | None = None
    shuffle_options: bool | None = None

    @model_validator(mode="after")
    def _not_null(self) -> Self:
        for name in ("title", "default_time_limit_sec", "shuffle_questions", "shuffle_options"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class QuizOrder(RootModel[Annotated[list[UUID], Field(max_length=MAX_QUIZ_QUESTIONS)]]):
    """Full order of questions: [question_id, ...]."""


class QuizSettings(BaseModel):
    id: UUID
    author_id: UUID
    title: str
    description: str | None
    default_time_limit_sec: int
    shuffle_questions: bool
    shuffle_options: bool
    created_at: datetime
    updated_at: datetime


class QuizCached(QuizSettings):
    """Value of quiz:{id}: settings and ordered question ids, not question data."""

    question_ids: list[UUID]


class QuizOut(QuizSettings):
    questions: list[QuestionWithAnswers]


class QuizCard(BaseModel):
    id: UUID
    title: str
    description: str | None
    question_count: int
    updated_at: datetime


class QuizCardList(RootModel[list[QuizCard]]):
    pass
