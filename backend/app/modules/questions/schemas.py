from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from app.modules.catalog.schemas import CategoryName, CategoryOut

# Limits not given by the spec are recorded in docs/decisions.md.
QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]
Explanation = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
OptionText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
TextAnswer = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
TagName = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=32)
]
TimeLimit = Annotated[int, Field(ge=5, le=300)]
Points = Annotated[int, Field(gt=0)]

MAX_OPTIONS = 10
MAX_TEXT_ANSWERS = 20


class QuestionType(StrEnum):
    SINGLE = "single"
    MULTIPLE = "multiple"
    TEXT = "text"


class OptionIn(BaseModel):
    text: OptionText
    is_correct: bool = False


class TextCheck(BaseModel):
    case_sensitive: bool = False
    fuzzy_distance: Annotated[int, Field(ge=0, le=2)] = 0


class CategoryRef(BaseModel):
    """Existing category by id, or get-or-create by name (deduplicated by slug)."""

    id: UUID | None = None
    name: CategoryName | None = None

    @model_validator(mode="after")
    def _id_or_name(self) -> Self:
        if self.id is None and self.name is None:
            raise ValueError("either id or name is required")
        return self


def _dedupe(tags: list[str] | None) -> list[str] | None:
    return None if tags is None else list(dict.fromkeys(tags))


Options = Annotated[list[OptionIn], Field(max_length=MAX_OPTIONS)]
TextAnswers = Annotated[list[TextAnswer], Field(max_length=MAX_TEXT_ANSWERS)]


class QuestionCreate(BaseModel):
    type: QuestionType
    text: QuestionText
    explanation: Explanation | None = None
    category: CategoryRef | None = None
    tags: list[TagName] = Field(default_factory=list)
    options: Options = Field(default_factory=list)
    text_answers: TextAnswers = Field(default_factory=list)
    text_check: TextCheck = Field(default_factory=TextCheck)
    time_limit_sec: TimeLimit | None = None
    points: Points = 1000

    _dedupe_tags = field_validator("tags")(_dedupe)


class QuestionUpdate(BaseModel):
    """Partial update: only fields present in the body change; lists are replaced whole."""

    type: QuestionType | None = None
    text: QuestionText | None = None
    explanation: Explanation | None = None
    category: CategoryRef | None = None
    tags: list[TagName] | None = None
    options: Options | None = None
    text_answers: TextAnswers | None = None
    text_check: TextCheck | None = None
    time_limit_sec: TimeLimit | None = None
    points: Points | None = None

    _dedupe_tags = field_validator("tags")(_dedupe)

    @model_validator(mode="after")
    def _not_null(self) -> Self:
        for name in ("type", "text", "tags", "options", "text_answers", "text_check", "points"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class OptionOut(BaseModel):
    id: UUID
    text: str
    is_correct: bool
    position: int


class QuestionWithAnswers(BaseModel):
    """Author view, includes correct answers. Never sent to other users or to events."""

    id: UUID
    author_id: UUID
    type: QuestionType
    text: str
    explanation: str | None
    category: CategoryOut | None
    tags: list[str]
    options: list[OptionOut]
    text_answers: list[str]
    text_check: TextCheck | None
    time_limit_sec: int | None
    points: int
    is_public: bool
    created_at: datetime
    updated_at: datetime


class OptionPublic(BaseModel):
    id: UUID
    text: str
    position: int


class AuthorOut(BaseModel):
    id: UUID
    display_name: str


class QuestionPublic(BaseModel):
    """Library view: no correctness fields and no explanation (it often reveals the answer)."""

    id: UUID
    author: AuthorOut
    type: QuestionType
    text: str
    category: CategoryOut | None
    tags: list[str]
    options: list[OptionPublic]
    time_limit_sec: int | None
    points: int
    created_at: datetime


class QuestionFilters(BaseModel):
    type: QuestionType | None = None
    category: UUID | None = None
    tag: (
        Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=32)]
        | None
    ) = None
    q: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    offset: Annotated[int, Field(ge=0)] = 0


class QuestionIdsPage(BaseModel):
    """Cache value for "my questions": ids only, cards come from q:{id}:full."""

    ids: list[UUID]
    total: int


class QuestionPage(BaseModel):
    items: list[QuestionWithAnswers]
    total: int
