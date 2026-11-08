from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status

from app.modules.auth.dependencies import CurrentUser
from app.modules.quizzes.schemas import QuizCardList, QuizCreate, QuizOrder, QuizOut, QuizUpdate
from app.modules.quizzes.service import QuizzesService, get_quizzes_service

router = APIRouter(prefix="/quizzes", tags=["quizzes"])

Service = Annotated[QuizzesService, Depends(get_quizzes_service)]


@router.get("")
async def list_quizzes(user: CurrentUser, service: Service) -> QuizCardList:
    return QuizCardList(await service.list_mine(user.id))


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_quiz(body: QuizCreate, user: CurrentUser, service: Service) -> QuizOut:
    return await service.create(user.id, body)


@router.get("/{quiz_id}")
async def get_quiz(quiz_id: UUID, user: CurrentUser, service: Service) -> QuizOut:
    return await service.get(user.id, quiz_id)


@router.patch("/{quiz_id}")
async def update_quiz(
    quiz_id: UUID, body: QuizUpdate, user: CurrentUser, service: Service
) -> QuizOut:
    return await service.update(user.id, quiz_id, body)


@router.delete("/{quiz_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_quiz(quiz_id: UUID, user: CurrentUser, service: Service) -> Response:
    await service.delete(user.id, quiz_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{quiz_id}/questions")
async def set_quiz_order(
    quiz_id: UUID, body: QuizOrder, user: CurrentUser, service: Service
) -> QuizOut:
    return await service.set_order(user.id, quiz_id, body.root)
