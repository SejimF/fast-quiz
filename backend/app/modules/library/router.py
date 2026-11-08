from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import ValidationError

from app.core.errors import validation_error
from app.modules.auth.dependencies import CurrentUser
from app.modules.library.schemas import CopyRequest, LibraryFilters, LibraryPage, LibrarySort
from app.modules.library.service import LibraryService, get_library_service
from app.modules.questions.schemas import QuestionWithAnswers

router = APIRouter(prefix="/library", tags=["library"])

Service = Annotated[LibraryService, Depends(get_library_service)]


def library_filters(
    category: UUID | None = None,
    tags: Annotated[list[str] | None, Query()] = None,
    tags_brackets: Annotated[list[str] | None, Query(alias="tags[]")] = None,
    q: str | None = None,
    sort: LibrarySort = LibrarySort.NEW,
    cursor: str | None = None,
    limit: int = 20,
) -> LibraryFilters:
    """Accepts both tags=a&tags=b and tags[]=a&tags[]=b."""
    try:
        return LibraryFilters(
            category=category,
            tags=[*(tags or []), *(tags_brackets or [])],
            q=q,
            sort=sort,
            cursor=cursor,
            limit=limit,
        )
    except ValidationError as exc:
        raise validation_error(
            {str(err["loc"][0]): err["msg"] for err in exc.errors() if err["loc"]}
        ) from exc


@router.get("/questions")
async def list_library(
    service: Service, filters: Annotated[LibraryFilters, Depends(library_filters)]
) -> LibraryPage:
    return await service.search(filters)


@router.post("/questions/{question_id}/copy")
async def copy_question(
    question_id: UUID, user: CurrentUser, service: Service, body: CopyRequest | None = None
) -> QuestionWithAnswers:
    return await service.copy(user.id, question_id, body.quiz_id if body else None)
