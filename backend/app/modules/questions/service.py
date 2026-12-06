import hashlib
from collections.abc import Sequence
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cache_keys, db
from app.core.cache import Cache, bump_after_commit, invalidate_after_commit
from app.core.db import get_session
from app.core.errors import AppError, validation_error
from app.core.text import normalize
from app.modules.catalog.schemas import CategoryOut
from app.modules.catalog.service import CatalogService, get_catalog_service
from app.modules.game.models import RoomRound
from app.modules.questions.models import Question, QuestionOption, QuestionTextAnswer
from app.modules.questions.repository import QuestionsRepository
from app.modules.questions.rules import check_integrity
from app.modules.questions.schemas import (
    AuthorOut,
    CategoryRef,
    OptionIn,
    OptionOut,
    OptionPublic,
    QuestionCreate,
    QuestionFilters,
    QuestionIdsPage,
    QuestionPage,
    QuestionPublic,
    QuestionType,
    QuestionUpdate,
    QuestionWithAnswers,
    TextCheck,
)
from app.modules.quizzes.models import QuizQuestion
from app.modules.users.service import UsersService, get_users_service

QUESTION_TTL_S = 3600
LIST_TTL_S = 10 * 60

_PUBLIC_FIELDS = {
    "id",
    "type",
    "text",
    "category",
    "tags",
    "time_limit_sec",
    "points",
    "created_at",
}


class _NotFound(Exception):
    pass


def _not_found() -> AppError:
    # Foreign and missing questions look the same (AC4, decisions.md).
    return AppError("NOT_FOUND", "Question not found", status_code=404)


def _filters_hash(filters: QuestionFilters) -> str:
    return hashlib.sha256(filters.model_dump_json().encode()).hexdigest()[:16]


class QuestionsService:
    def __init__(
        self, session: AsyncSession, cache: Cache, catalog: CatalogService, users: UsersService
    ) -> None:
        self._session = session
        self._repo = QuestionsRepository(session)
        self._cache = cache
        self._catalog = catalog
        self._users = users

    # --- reads ---

    async def get(self, author_id: UUID, question_id: UUID) -> QuestionWithAnswers:
        try:
            question = await self._cache.get_or_load(
                cache_keys.question_full(question_id),
                QUESTION_TTL_S,
                lambda: self._load(question_id),
                QuestionWithAnswers,
            )
        except _NotFound:
            raise _not_found() from None
        if question.author_id != author_id:
            raise _not_found()
        return question

    async def list_mine(self, author_id: UUID, filters: QuestionFilters) -> QuestionPage:
        async def load_ids() -> QuestionIdsPage:
            tag_id: UUID | None = None
            if filters.tag:
                tag = await self._catalog.find_tag(filters.tag)
                if tag is None:
                    return QuestionIdsPage(ids=[], total=0)
                tag_id = tag.id
            ids, total = await self._repo.search_author_ids(
                author_id,
                qtype=filters.type,
                category_id=filters.category,
                tag_id=tag_id,
                text_query=filters.q,
                limit=filters.limit,
                offset=filters.offset,
            )
            return QuestionIdsPage(ids=ids, total=total)

        version = await self._cache.version(cache_keys.user_questions_version(author_id))
        if version is None:
            page = await load_ids()
        else:
            key = cache_keys.user_questions_list(author_id, version, _filters_hash(filters))
            page = await self._cache.get_or_load(key, LIST_TTL_S, load_ids, QuestionIdsPage)
        items = await self._cards(page.ids)
        return QuestionPage(
            items=[item for item in items if item.author_id == author_id], total=page.total
        )

    async def cards(self, author_id: UUID, ids: Sequence[UUID]) -> list[QuestionWithAnswers]:
        """Author's own live questions in the given order; others are skipped."""
        return [card for card in await self._cards(ids) if card.author_id == author_id]

    async def owned_ids(self, author_id: UUID, ids: Sequence[UUID]) -> set[UUID]:
        """Ids from the list that are live questions of this author."""
        return await self._repo.owned_live_ids(author_id, ids)

    async def _cards(self, ids: Sequence[UUID]) -> list[QuestionWithAnswers]:
        """Cards via MGET of q:{id}:full; misses are loaded in one query and cached."""
        keys = [cache_keys.question_full(question_id) for question_id in ids]
        cached = await self._cache.get_many(keys, QuestionWithAnswers)
        missing = [qid for qid, hit in zip(ids, cached, strict=True) if hit is None]
        loaded = {q.id: q for q in await self._to_out_many(await self._repo.get_many_live(missing))}
        await self._cache.set_many(
            {cache_keys.question_full(qid): card for qid, card in loaded.items()}, QUESTION_TTL_S
        )
        result: list[QuestionWithAnswers] = []
        for qid, hit in zip(ids, cached, strict=True):
            card = hit or loaded.get(qid)
            if card is not None:
                result.append(card)
        return result

    # --- library ---

    async def public_cards(self, ids: Sequence[UUID]) -> list[QuestionPublic]:
        """Public cards via MGET of q:{id}:public; non-public ids are skipped."""
        keys = [cache_keys.question_public(question_id) for question_id in ids]
        cached = await self._cache.get_many(keys, QuestionPublic)
        missing = [qid for qid, hit in zip(ids, cached, strict=True) if hit is None]
        public = [q for q in await self._repo.get_many_live(missing) if q.is_public]
        loaded = {card.id: card for card in await self._to_public_many(public)}
        await self._cache.set_many(
            {cache_keys.question_public(qid): card for qid, card in loaded.items()},
            QUESTION_TTL_S,
        )
        result: list[QuestionPublic] = []
        for qid, hit in zip(ids, cached, strict=True):
            card = hit or loaded.get(qid)
            if card is not None:
                result.append(card)
        return result

    async def search_public(
        self,
        *,
        category_id: UUID | None,
        tags: Sequence[str],
        text_query: str | None,
        newest_first: bool,
        after: tuple[datetime, UUID] | None,
        limit: int,
    ) -> list[tuple[UUID, datetime]]:
        tag_ids: list[UUID] = []
        for name in tags:
            tag = await self._catalog.find_tag(name)
            if tag is None:
                return []
            tag_ids.append(tag.id)
        return await self._repo.search_public(
            category_id=category_id,
            tag_ids=tag_ids,
            text_query=text_query,
            newest_first=newest_first,
            after=after,
            limit=limit,
        )

    async def copy_public(self, user_id: UUID, question_id: UUID) -> UUID:
        """Copy a public question to the user, without committing (the caller commits).

        The user's own question is not copied: its id is returned (decisions.md).
        """
        source = await self._repo.get_live(question_id)
        if source is None or not source.is_public:
            raise _not_found()
        if source.author_id == user_id:
            return source.id
        text_check = TextCheck.model_validate(source.text_check or {})
        question = Question(
            author_id=user_id,
            type=source.type,
            text=source.text,
            explanation=source.explanation,
            points=source.points,
            time_limit_sec=source.time_limit_sec,
            category_id=source.category_id,
            source_question_id=source.id,
        )
        _set_answers(
            question,
            source.type,
            [OptionIn(text=o.text, is_correct=o.is_correct) for o in source.options],
            [a.answer for a in source.text_answers],
            text_check,
        )
        await self._repo.add(question)
        await self._repo.replace_tags(question.id, [link.tag_id for link in source.tag_links])
        self._after_change(user_id, question.id)
        return question.id

    async def _to_public_many(self, questions: Sequence[Question]) -> list[QuestionPublic]:
        authors: dict[UUID, AuthorOut] = {}
        for author_id in {q.author_id for q in questions}:
            profile = await self._users.get_profile(author_id)
            if profile is not None:
                authors[author_id] = AuthorOut(id=author_id, display_name=profile.display_name)
        return [
            QuestionPublic(
                **full.model_dump(include=_PUBLIC_FIELDS),
                author=authors[full.author_id],
                options=[
                    OptionPublic(id=o.id, text=o.text, position=o.position) for o in full.options
                ],
            )
            for full in await self._to_out_many(questions)
            if full.author_id in authors
        ]

    async def _load(self, question_id: UUID) -> QuestionWithAnswers:
        question = await self._repo.get_live(question_id)
        if question is None:
            raise _NotFound
        return (await self._to_out_many([question]))[0]

    async def _to_out_many(self, questions: Sequence[Question]) -> list[QuestionWithAnswers]:
        categories = await self._catalog.categories_by_ids(
            [q.category_id for q in questions if q.category_id is not None]
        )
        tags = await self._catalog.tags_by_ids(
            [link.tag_id for q in questions for link in q.tag_links]
        )
        return [_to_out(q, categories, {k: v.name for k, v in tags.items()}) for q in questions]

    # --- writes ---

    async def create(self, author_id: UUID, data: QuestionCreate) -> QuestionWithAnswers:
        _raise_if_invalid(data.type, data.options, data.text_answers)
        question = Question(
            author_id=author_id,
            type=data.type,
            text=data.text,
            explanation=data.explanation,
            points=data.points,
            time_limit_sec=data.time_limit_sec,
            category_id=await self._resolve_category(author_id, data.category),
        )
        _set_answers(question, data.type, data.options, data.text_answers, data.text_check)
        await self._repo.add(question)
        await self._set_tags(question, data.tags)
        self._after_change(author_id, question.id)
        await db.commit(self._session)
        return await self._load(question.id)

    async def update(
        self, author_id: UUID, question_id: UUID, data: QuestionUpdate
    ) -> QuestionWithAnswers:
        question = await self._owned(author_id, question_id)
        given = data.model_fields_set

        qtype = data.type if data.type is not None else question.type
        options = (
            data.options
            if data.options is not None
            else [OptionIn(text=o.text, is_correct=o.is_correct) for o in question.options]
        )
        answers = (
            data.text_answers
            if data.text_answers is not None
            else [a.answer for a in question.text_answers]
        )
        current_check = TextCheck.model_validate(question.text_check or {})
        text_check = (
            current_check.model_copy(update=data.text_check.model_dump(exclude_unset=True))
            if data.text_check is not None
            else current_check
        )
        _raise_if_invalid(qtype, options, answers)

        question.type = qtype
        if data.text is not None:
            question.text = data.text
        if "explanation" in given:
            question.explanation = data.explanation
        if data.points is not None:
            question.points = data.points
        if "time_limit_sec" in given:
            question.time_limit_sec = data.time_limit_sec
        if "category" in given:
            if data.category is None and question.is_public:
                raise validation_error({"category": "A public question needs a category"})
            question.category_id = await self._resolve_category(author_id, data.category)
        answers_changed = {"type", "options", "text_answers", "text_check"} & given
        if answers_changed:
            _set_answers(question, qtype, options, answers, text_check)
        if data.tags is not None:
            await self._set_tags(question, data.tags)
        question.updated_at = func.now()  # database time, same source as created_at

        await self._session.flush()
        self._after_change(author_id, question.id, public=question.is_public)
        await db.commit(self._session)
        return await self._load(question.id)

    async def set_public(
        self, author_id: UUID, question_id: UUID, *, public: bool
    ) -> QuestionWithAnswers:
        question = await self._owned(author_id, question_id)
        if public and question.category_id is None:
            raise validation_error({"category": "A public question needs a category"})
        if question.is_public != public:
            question.is_public = public
            question.updated_at = func.now()
            await self._session.flush()
            self._after_change(author_id, question.id, public=True)
            await db.commit(self._session)
        return await self._load(question.id)

    async def delete(self, author_id: UUID, question_id: UUID) -> None:
        question = await self._owned(author_id, question_id)
        was_public = question.is_public
        used = await self._session.scalar(
            select(RoomRound.id).where(RoomRound.question_id == question_id).limit(1)
        )
        if used is not None:
            question.deleted_at = func.now()
            question.is_public = False
            quizzes = await self._session.scalars(
                delete(QuizQuestion)
                .where(QuizQuestion.question_id == question_id)
                .returning(QuizQuestion.quiz_id)
            )
            invalidate_after_commit(
                self._session,
                self._cache,
                cache_keys.user_quizzes(author_id),
                *(cache_keys.quiz(quiz_id) for quiz_id in quizzes),
            )
        elif not await self._repo.delete(question_id):
            raise AppError(
                "QUESTION_IN_USE",
                "Question is used in a quiz; remove it from the quiz first",
                status_code=409,
            )
        self._after_change(author_id, question_id, public=was_public)
        await db.commit(self._session)

    async def _owned(self, author_id: UUID, question_id: UUID) -> Question:
        question = await self._repo.get_live(question_id, for_update=True)
        if question is None or question.author_id != author_id:
            raise _not_found()
        return question

    async def _resolve_category(self, author_id: UUID, ref: CategoryRef | None) -> UUID | None:
        if ref is None:
            return None
        category, _ = await self._catalog.resolve_category(
            author_id=author_id, name=ref.name, category_id=ref.id
        )
        return category.id

    async def _set_tags(self, question: Question, names: Sequence[str]) -> None:
        tags = await self._catalog.ensure_tags(names)
        await self._repo.replace_tags(question.id, [tag.id for tag in tags])

    def _after_change(self, author_id: UUID, question_id: UUID, *, public: bool = False) -> None:
        """public: the question is or was in the library, so its pages are stale too."""
        invalidate_after_commit(
            self._session,
            self._cache,
            cache_keys.question_full(question_id),
            cache_keys.question_public(question_id),
        )
        bump_after_commit(self._session, self._cache, cache_keys.user_questions_version(author_id))
        if public:
            bump_after_commit(self._session, self._cache, cache_keys.library_version())


def _raise_if_invalid(
    qtype: QuestionType, options: Sequence[OptionIn], text_answers: Sequence[str]
) -> None:
    errors = check_integrity(qtype, options, text_answers)
    if errors:
        raise validation_error(errors)


def _set_answers(
    question: Question,
    qtype: QuestionType,
    options: Sequence[OptionIn],
    text_answers: Sequence[str],
    text_check: TextCheck,
) -> None:
    if qtype is QuestionType.TEXT:
        question.options = []
        question.text_answers = [
            QuestionTextAnswer(
                answer=answer,
                normalized=normalize(answer, case_sensitive=text_check.case_sensitive),
            )
            for answer in text_answers
        ]
        question.text_check = text_check.model_dump()
    else:
        question.text_answers = []
        question.options = [
            QuestionOption(text=o.text, is_correct=o.is_correct, position=i)
            for i, o in enumerate(options)
        ]
        question.text_check = None


def _to_out(
    question: Question, categories: dict[UUID, CategoryOut], tag_names: dict[UUID, str]
) -> QuestionWithAnswers:
    return QuestionWithAnswers(
        id=question.id,
        author_id=question.author_id,
        type=question.type,
        text=question.text,
        explanation=question.explanation,
        category=categories.get(question.category_id) if question.category_id else None,
        tags=sorted(tag_names[link.tag_id] for link in question.tag_links),
        options=[
            OptionOut(id=o.id, text=o.text, is_correct=o.is_correct, position=o.position)
            for o in question.options
        ],
        text_answers=[a.answer for a in question.text_answers],
        text_check=TextCheck.model_validate(question.text_check) if question.text_check else None,
        time_limit_sec=question.time_limit_sec,
        points=question.points,
        is_public=question.is_public,
        created_at=question.created_at,
        updated_at=question.updated_at,
    )


def get_questions_service(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
    users: Annotated[UsersService, Depends(get_users_service)],
) -> QuestionsService:
    return QuestionsService(session, request.app.state.cache, catalog, users)
