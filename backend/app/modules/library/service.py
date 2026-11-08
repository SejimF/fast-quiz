import base64
import binascii
import hashlib
import json
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cache_keys, db
from app.core.cache import Cache
from app.core.db import get_session
from app.core.errors import validation_error
from app.modules.library.schemas import LibraryFilters, LibraryIdsPage, LibraryPage, LibrarySort
from app.modules.questions.schemas import QuestionWithAnswers
from app.modules.questions.service import QuestionsService, get_questions_service
from app.modules.quizzes.service import QuizzesService, get_quizzes_service

PAGE_TTL_S = 5 * 60


def encode_cursor(created_at: datetime, question_id: UUID) -> str:
    raw = json.dumps([created_at.isoformat(), str(question_id)]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        created_at, question_id = json.loads(raw)
        return datetime.fromisoformat(created_at), UUID(question_id)
    except (binascii.Error, ValueError, TypeError) as exc:
        raise validation_error({"cursor": "Invalid cursor"}) from exc


def _filters_hash(filters: LibraryFilters) -> str:
    return hashlib.sha256(filters.model_dump_json().encode()).hexdigest()[:16]


class LibraryService:
    def __init__(
        self,
        session: AsyncSession,
        cache: Cache,
        questions: QuestionsService,
        quizzes: QuizzesService,
    ) -> None:
        self._session = session
        self._cache = cache
        self._questions = questions
        self._quizzes = quizzes

    async def search(self, filters: LibraryFilters) -> LibraryPage:
        after = decode_cursor(filters.cursor) if filters.cursor else None

        async def load() -> LibraryIdsPage:
            rows = await self._questions.search_public(
                category_id=filters.category,
                tags=filters.tags,
                text_query=filters.q,
                newest_first=filters.sort is LibrarySort.NEW,
                after=after,
                limit=filters.limit + 1,
            )
            page = rows[: filters.limit]
            more = len(rows) > filters.limit
            return LibraryIdsPage(
                ids=[qid for qid, _ in page],
                next_cursor=encode_cursor(page[-1][1], page[-1][0]) if more else None,
            )

        version = await self._cache.version(cache_keys.library_version())
        if version is None:
            ids_page = await load()
        else:
            key = cache_keys.library_page(version, _filters_hash(filters))
            ids_page = await self._cache.get_or_load(key, PAGE_TTL_S, load, LibraryIdsPage)
        items = await self._questions.public_cards(ids_page.ids)
        return LibraryPage(items=items, next_cursor=ids_page.next_cursor)

    async def copy(
        self, user_id: UUID, question_id: UUID, quiz_id: UUID | None
    ) -> QuestionWithAnswers:
        """One transaction: the copy and, with quiz_id, its place at the end of the quiz."""
        if quiz_id is not None:
            await self._quizzes.get(user_id, quiz_id)  # 404 before anything is written
        copy_id = await self._questions.copy_public(user_id, question_id)
        if quiz_id is not None:
            await self._quizzes.append_question(user_id, quiz_id, copy_id)
        await db.commit(self._session)
        return await self._questions.get(user_id, copy_id)


def get_library_service(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    questions: Annotated[QuestionsService, Depends(get_questions_service)],
    quizzes: Annotated[QuizzesService, Depends(get_quizzes_service)],
) -> LibraryService:
    return LibraryService(session, request.app.state.cache, questions, quizzes)
