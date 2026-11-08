from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from app.modules.auth.dependencies import CurrentUser
from app.modules.questions.schemas import (
    QuestionCreate,
    QuestionFilters,
    QuestionPage,
    QuestionUpdate,
    QuestionWithAnswers,
)
from app.modules.questions.service import QuestionsService, get_questions_service

router = APIRouter(prefix="/questions", tags=["questions"])

Service = Annotated[QuestionsService, Depends(get_questions_service)]


@router.get("/mine")
async def list_mine(
    user: CurrentUser, service: Service, filters: Annotated[QuestionFilters, Query()]
) -> QuestionPage:
    return await service.list_mine(user.id, filters)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_question(
    body: QuestionCreate, user: CurrentUser, service: Service
) -> QuestionWithAnswers:
    return await service.create(user.id, body)


@router.get("/{question_id}")
async def get_question(
    question_id: UUID, user: CurrentUser, service: Service
) -> QuestionWithAnswers:
    return await service.get(user.id, question_id)


@router.patch("/{question_id}")
async def update_question(
    question_id: UUID, body: QuestionUpdate, user: CurrentUser, service: Service
) -> QuestionWithAnswers:
    return await service.update(user.id, question_id, body)


@router.post("/{question_id}/publish")
async def publish_question(
    question_id: UUID, user: CurrentUser, service: Service
) -> QuestionWithAnswers:
    return await service.set_public(user.id, question_id, public=True)


@router.post("/{question_id}/unpublish")
async def unpublish_question(
    question_id: UUID, user: CurrentUser, service: Service
) -> QuestionWithAnswers:
    return await service.set_public(user.id, question_id, public=False)


@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(question_id: UUID, user: CurrentUser, service: Service) -> Response:
    await service.delete(user.id, question_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
