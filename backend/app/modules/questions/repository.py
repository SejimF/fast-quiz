from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, delete, func, insert, select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.questions.models import Question, QuestionTag
from app.modules.questions.schemas import QuestionType


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _with_children(query: Select[Question]) -> Select[Question]:
    # populate_existing: reload collections even if the object is already in the session.
    return query.options(
        selectinload(Question.options),
        selectinload(Question.text_answers),
        selectinload(Question.tag_links),
    ).execution_options(populate_existing=True)


class QuestionsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, question: Question) -> Question:
        self._session.add(question)
        await self._session.flush()
        return question

    async def get_live(self, question_id: UUID, *, for_update: bool = False) -> Question | None:
        """A question that is not soft-deleted, with options, answers and tag links loaded."""
        query = _with_children(
            select(Question).where(Question.id == question_id, Question.deleted_at.is_(None))
        )
        if for_update:
            query = query.with_for_update(of=Question)
        return await self._session.scalar(query)

    async def get_many_live(self, ids: Sequence[UUID]) -> Sequence[Question]:
        if not ids:
            return []
        query = _with_children(
            select(Question).where(Question.id.in_(ids), Question.deleted_at.is_(None))
        )
        return (await self._session.scalars(query)).all()

    async def delete(self, question_id: UUID) -> bool:
        """Delete with DB cascades. False if a RESTRICT reference (a quiz) blocks it."""
        try:
            async with self._session.begin_nested():
                await self._session.execute(delete(Question).where(Question.id == question_id))
        except IntegrityError:
            return False
        return True

    async def owned_live_ids(self, author_id: UUID, ids: Sequence[UUID]) -> set[UUID]:
        if not ids:
            return set()
        rows = await self._session.scalars(
            select(Question.id).where(
                Question.id.in_(ids),
                Question.author_id == author_id,
                Question.deleted_at.is_(None),
            )
        )
        return set(rows)

    async def replace_tags(self, question_id: UUID, tag_ids: Sequence[UUID]) -> None:
        await self._session.execute(
            delete(QuestionTag).where(QuestionTag.question_id == question_id)
        )
        if tag_ids:
            await self._session.execute(
                insert(QuestionTag),
                [{"question_id": question_id, "tag_id": tag_id} for tag_id in tag_ids],
            )

    async def search_public(
        self,
        *,
        category_id: UUID | None,
        tag_ids: Sequence[UUID],
        text_query: str | None,
        newest_first: bool,
        after: tuple[datetime, UUID] | None,
        limit: int,
    ) -> list[tuple[UUID, datetime]]:
        """Keyset page of public live questions ordered by (created_at, id)."""
        query = select(Question.id, Question.created_at).where(
            Question.is_public.is_(True), Question.deleted_at.is_(None)
        )
        if category_id is not None:
            query = query.where(Question.category_id == category_id)
        for tag_id in tag_ids:
            query = query.where(
                Question.id.in_(select(QuestionTag.question_id).where(QuestionTag.tag_id == tag_id))
            )
        if text_query:
            query = query.where(Question.text.ilike(f"%{_escape_like(text_query)}%", escape="\\"))
        key = tuple_(Question.created_at, Question.id)
        if after is not None:
            query = query.where(key < tuple_(*after) if newest_first else key > tuple_(*after))
        if newest_first:
            query = query.order_by(Question.created_at.desc(), Question.id.desc())
        else:
            query = query.order_by(Question.created_at.asc(), Question.id.asc())
        rows = await self._session.execute(query.limit(limit))
        return [(row.id, row.created_at) for row in rows]

    async def search_author_ids(
        self,
        author_id: UUID,
        *,
        qtype: QuestionType | None,
        category_id: UUID | None,
        tag_id: UUID | None,
        text_query: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[UUID], int]:
        conditions = [Question.author_id == author_id, Question.deleted_at.is_(None)]
        if qtype is not None:
            conditions.append(Question.type == qtype)
        if category_id is not None:
            conditions.append(Question.category_id == category_id)
        if text_query:
            conditions.append(Question.text.ilike(f"%{_escape_like(text_query)}%", escape="\\"))
        base = select(Question.id).where(*conditions)
        if tag_id is not None:
            base = base.join(QuestionTag, QuestionTag.question_id == Question.id).where(
                QuestionTag.tag_id == tag_id
            )
        total = await self._session.scalar(select(func.count()).select_from(base.subquery()))
        page = (
            base.order_by(Question.created_at.desc(), Question.id.desc())
            .limit(limit)
            .offset(offset)
        )
        ids = list((await self._session.scalars(page)).all())
        return ids, total or 0
