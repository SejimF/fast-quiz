from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cache_keys, db
from app.core.cache import Cache, invalidate_after_commit
from app.core.db import get_session
from app.core.errors import AppError, validation_error
from app.modules.questions.service import QuestionsService, get_questions_service
from app.modules.quizzes.models import Quiz
from app.modules.quizzes.repository import QuizzesRepository
from app.modules.quizzes.schemas import (
    QuizCached,
    QuizCard,
    QuizCardList,
    QuizCreate,
    QuizOut,
    QuizSettings,
    QuizUpdate,
)

QUIZ_TTL_S = 3600
LIST_TTL_S = 10 * 60


class _NotFound(Exception):
    pass


def _not_found() -> AppError:
    # Foreign and missing quizzes look the same, as questions do (decisions.md).
    return AppError("NOT_FOUND", "Quiz not found", status_code=404)


class QuizzesService:
    def __init__(self, session: AsyncSession, cache: Cache, questions: QuestionsService) -> None:
        self._session = session
        self._repo = QuizzesRepository(session)
        self._cache = cache
        self._questions = questions

    async def list_mine(self, author_id: UUID) -> list[QuizCard]:
        cards = await self._cache.get_or_load(
            cache_keys.user_quizzes(author_id),
            LIST_TTL_S,
            lambda: self._load_cards(author_id),
            QuizCardList,
        )
        return cards.root

    async def _load_cards(self, author_id: UUID) -> QuizCardList:
        return QuizCardList(await self._repo.cards(author_id))

    async def get(self, author_id: UUID, quiz_id: UUID) -> QuizOut:
        try:
            cached = await self._cache.get_or_load(
                cache_keys.quiz(quiz_id), QUIZ_TTL_S, lambda: self._load(quiz_id), QuizCached
            )
        except _NotFound:
            raise _not_found() from None
        if cached.author_id != author_id:
            raise _not_found()
        return await self._to_out(cached)

    async def create(self, author_id: UUID, data: QuizCreate) -> QuizOut:
        quiz = await self._repo.add(Quiz(author_id=author_id, **data.model_dump()))
        self._after_change(author_id, quiz.id)
        await db.commit(self._session)
        return await self.get(author_id, quiz.id)

    async def update(self, author_id: UUID, quiz_id: UUID, data: QuizUpdate) -> QuizOut:
        quiz = await self._owned(author_id, quiz_id)
        for name, value in data.model_dump(exclude_unset=True).items():
            setattr(quiz, name, value)
        quiz.updated_at = func.now()  # database time, same source as created_at
        await self._session.flush()
        self._after_change(author_id, quiz_id)
        await db.commit(self._session)
        return await self.get(author_id, quiz_id)

    async def set_order(self, author_id: UUID, quiz_id: UUID, question_ids: list[UUID]) -> QuizOut:
        quiz = await self._owned(author_id, quiz_id)
        if len(set(question_ids)) != len(question_ids):
            raise validation_error({"questions": "Questions must not repeat"})
        owned = await self._questions.owned_ids(author_id, question_ids)
        if len(owned) != len(question_ids):
            raise validation_error({"questions": "Only your own existing questions are allowed"})
        await self._repo.replace_questions(quiz_id, question_ids)
        quiz.updated_at = func.now()
        await self._session.flush()
        self._after_change(author_id, quiz_id)
        await db.commit(self._session)
        return await self.get(author_id, quiz_id)

    async def append_question(self, author_id: UUID, quiz_id: UUID, question_id: UUID) -> None:
        """Put an own question at the end of the quiz, without committing (the caller commits).

        A question already in the quiz stays where it is.
        """
        quiz = await self._owned(author_id, quiz_id)
        if not await self._questions.owned_ids(author_id, [question_id]):
            raise validation_error({"questions": "Only your own existing questions are allowed"})
        ids = await self._repo.question_ids(quiz_id)
        if question_id in ids:
            return
        await self._repo.replace_questions(quiz_id, [*ids, question_id])
        quiz.updated_at = func.now()
        await self._session.flush()
        self._after_change(author_id, quiz_id)

    async def delete(self, author_id: UUID, quiz_id: UUID) -> None:
        quiz = await self._owned(author_id, quiz_id)
        await self._repo.delete(quiz)
        self._after_change(author_id, quiz_id)
        await db.commit(self._session)

    async def _owned(self, author_id: UUID, quiz_id: UUID) -> Quiz:
        quiz = await self._repo.get(quiz_id, for_update=True)
        if quiz is None or quiz.author_id != author_id:
            raise _not_found()
        return quiz

    async def _load(self, quiz_id: UUID) -> QuizCached:
        quiz = await self._repo.get(quiz_id)
        if quiz is None:
            raise _NotFound
        settings = QuizSettings.model_validate(quiz, from_attributes=True)
        return QuizCached(
            **settings.model_dump(), question_ids=await self._repo.question_ids(quiz_id)
        )

    async def _to_out(self, cached: QuizCached) -> QuizOut:
        questions = await self._questions.cards(cached.author_id, cached.question_ids)
        return QuizOut(**cached.model_dump(exclude={"question_ids"}), questions=questions)

    def _after_change(self, author_id: UUID, quiz_id: UUID) -> None:
        invalidate_after_commit(
            self._session, self._cache, cache_keys.quiz(quiz_id), cache_keys.user_quizzes(author_id)
        )


def get_quizzes_service(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    questions: Annotated[QuestionsService, Depends(get_questions_service)],
) -> QuizzesService:
    return QuizzesService(session, request.app.state.cache, questions)
