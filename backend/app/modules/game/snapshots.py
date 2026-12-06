import random
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.game.schemas import QuestionSnapshot, SnapshotOption
from app.modules.questions.repository import QuestionsRepository
from app.modules.questions.schemas import TextCheck

PLAN = TypeAdapter(list[QuestionSnapshot])
ORDER = TypeAdapter(list[UUID])


async def snapshot_questions(
    session: AsyncSession,
    question_ids: list[UUID],
    default_limit: int,
    *,
    shuffle_options: bool,
) -> list[QuestionSnapshot]:
    questions = {q.id: q for q in await QuestionsRepository(session).get_many_live(question_ids)}
    snapshots = []
    for question_id in question_ids:
        question = questions.get(question_id)
        if question is None:
            continue
        options = [
            SnapshotOption.model_validate(option, from_attributes=True)
            for option in question.options
        ]
        if shuffle_options:
            random.shuffle(options)
        snapshots.append(
            QuestionSnapshot(
                id=question.id,
                type=question.type,
                text=question.text,
                options=options,
                text_answers=[entry.answer for entry in question.text_answers],
                text_check=TextCheck.model_validate(question.text_check or {}),
                explanation=question.explanation,
                time_limit_sec=question.time_limit_sec or default_limit,
                points=question.points,
            )
        )
    return snapshots
