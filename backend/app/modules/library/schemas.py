from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.modules.questions.schemas import QuestionPublic, TagName

LIBRARY_PAGE_MAX = 50


class LibrarySort(StrEnum):
    NEW = "new"
    OLD = "old"


class LibraryFilters(BaseModel):
    category: UUID | None = None
    tags: list[TagName] = Field(default_factory=list, max_length=10)
    q: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    sort: LibrarySort = LibrarySort.NEW
    cursor: Annotated[str, StringConstraints(max_length=200)] | None = None
    limit: Annotated[int, Field(ge=1, le=LIBRARY_PAGE_MAX)] = 20


class LibraryIdsPage(BaseModel):
    """Cache value of lib:v{n}:{hash}: ids and the next cursor, cards come from q:{id}:public."""

    ids: list[UUID]
    next_cursor: str | None


class LibraryPage(BaseModel):
    items: list[QuestionPublic]
    next_cursor: str | None


class CopyRequest(BaseModel):
    quiz_id: UUID | None = None
