from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.quizzes.models import Quiz, QuizQuestion
from app.modules.quizzes.schemas import QuizCard


class QuizzesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, quiz: Quiz) -> Quiz:
        self._session.add(quiz)
        await self._session.flush()
        await self._session.refresh(quiz)
        return quiz

    async def get(self, quiz_id: UUID, *, for_update: bool = False) -> Quiz | None:
        query = select(Quiz).where(Quiz.id == quiz_id).execution_options(populate_existing=True)
        if for_update:
            query = query.with_for_update()
        return (await self._session.execute(query)).scalar_one_or_none()

    async def question_ids(self, quiz_id: UUID) -> list[UUID]:
        rows = await self._session.execute(
            select(QuizQuestion.question_id)
            .where(QuizQuestion.quiz_id == quiz_id)
            .order_by(QuizQuestion.position)
        )
        return list(rows.scalars())

    async def replace_questions(self, quiz_id: UUID, question_ids: Sequence[UUID]) -> None:
        await self._session.execute(delete(QuizQuestion).where(QuizQuestion.quiz_id == quiz_id))
        if question_ids:
            await self._session.execute(
                insert(QuizQuestion),
                [
                    {"quiz_id": quiz_id, "question_id": qid, "position": position}
                    for position, qid in enumerate(question_ids)
                ],
            )

    async def cards(self, author_id: UUID) -> list[QuizCard]:
        count = (
            select(func.count())
            .where(QuizQuestion.quiz_id == Quiz.id)
            .correlate(Quiz)
            .scalar_subquery()
        )
        rows = await self._session.execute(
            select(Quiz.id, Quiz.title, Quiz.description, count, Quiz.updated_at)
            .where(Quiz.author_id == author_id)
            .order_by(Quiz.updated_at.desc(), Quiz.id.desc())
        )
        return [
            QuizCard(
                id=row[0],
                title=row[1],
                description=row[2],
                question_count=row[3],
                updated_at=row[4],
            )
            for row in rows
        ]

    async def delete(self, quiz: Quiz) -> None:
        await self._session.delete(quiz)
        await self._session.flush()
