from collections import Counter
from collections.abc import Sequence
from itertools import accumulate
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cache_keys
from app.core.cache import Cache
from app.core.db import get_session
from app.core.errors import AppError
from app.modules.game.models import Answer
from app.modules.game.schemas import QuestionSnapshot
from app.modules.results.repository import ResultsRepository
from app.modules.results.schemas import (
    AnswerStatus,
    FinishedRoom,
    HistoryItem,
    LeaderboardEntry,
    ResultAnswer,
    ResultQuestion,
    ResultRound,
    ResultSeries,
    ResultUser,
    RoomResults,
    RoundStats,
    ScoreSeries,
)
from app.modules.rooms.models import Room
from app.modules.rooms.schemas import RoomSettings
from app.modules.rooms.status import RoomStatus


def forbidden() -> AppError:
    return AppError("FORBIDDEN", "Room participation required", status_code=403)


def room_details(room: Room) -> FinishedRoom:
    assert room.started_at is not None and room.finished_at is not None
    return FinishedRoom(
        id=room.id,
        quiz_title=RoomSettings.model_validate(room.settings).title,
        started_at=room.started_at,
        finished_at=room.finished_at,
    )


def answer_details(user_id: UUID, answer: Answer | None) -> ResultAnswer:
    if answer is None:
        return ResultAnswer(
            user_id=user_id,
            status=AnswerStatus.NO_ANSWER,
            value=None,
            time_ms=None,
            score=0,
        )
    status = AnswerStatus.WRONG
    if answer.is_correct:
        status = AnswerStatus.CORRECT
    elif answer.partial_ratio is not None and answer.partial_ratio > 0:
        status = AnswerStatus.PARTIAL
    return ResultAnswer(
        user_id=user_id,
        status=status,
        value=answer.text_answer if answer.text_answer is not None else answer.selected_option_ids,
        time_ms=answer.response_time_ms,
        score=answer.score,
    )


def average_time(answers: Sequence[ResultAnswer]) -> int | None:
    times = [answer.time_ms for answer in answers if answer.time_ms is not None]
    return (sum(times) + len(times) // 2) // len(times) if times else None


class ResultsService:
    def __init__(self, session: AsyncSession, cache: Cache) -> None:
        self.repo = ResultsRepository(session)
        self.cache = cache

    async def get(self, room_id: UUID, user_id: UUID) -> RoomResults:
        snapshot = await self.cache.get_or_load(
            cache_keys.room_results(room_id),
            86400,
            lambda: self._load(room_id, user_id),
            RoomResults,
        )
        if all(entry.user.id != user_id for entry in snapshot.leaderboard):
            raise forbidden()
        return snapshot

    async def history(self, user_id: UUID) -> list[HistoryItem]:
        return [
            HistoryItem(
                **room_details(room).model_dump(),
                rank=player.final_rank,
                score=player.final_score,
            )
            for room, player in await self.repo.history(user_id)
            if player.final_rank is not None and player.final_score is not None
        ]

    async def _load(self, room_id: UUID, user_id: UUID) -> RoomResults:
        room = await self.repo.room(room_id)
        if room is None:
            raise AppError("NOT_FOUND", "Room not found", status_code=404)
        member = await self.repo.member(room_id, user_id)
        if member is None or member.kicked:
            raise forbidden()
        if room.status != RoomStatus.FINISHED:
            raise AppError("ROOM_NOT_FINISHED", "The room has not finished", status_code=409)
        if member.final_rank is None:
            raise forbidden()
        players = await self.repo.players(room_id)
        answers_by_key = {
            (answer.round_id, answer.user_id): answer for answer in await self.repo.answers(room_id)
        }
        player_answers: dict[UUID, list[ResultAnswer]] = {user.id: [] for _, user in players}
        rounds = []
        for round_ in await self.repo.rounds(room_id):
            snapshot = QuestionSnapshot.model_validate(round_.question_snapshot)
            answers = []
            for player_id, entries in player_answers.items():
                answer = answer_details(player_id, answers_by_key.get((round_.id, player_id)))
                entries.append(answer)
                answers.append(answer)
            correct = sum(answer.status == AnswerStatus.CORRECT for answer in answers)
            rounds.append(
                ResultRound(
                    index=round_.index,
                    question=ResultQuestion(
                        **snapshot.public().model_dump(),
                        correct=snapshot.correct_values(),
                        explanation=snapshot.explanation,
                    ),
                    answers=answers,
                    stats=RoundStats(
                        correct_ratio=correct / len(answers) if answers else 0,
                        avg_time_ms=average_time(answers),
                    ),
                )
            )

        leaderboard = []
        cumulative = []
        for player, user in players:
            assert player.final_rank is not None and player.final_score is not None
            entries = player_answers[user.id]
            counts = Counter(entry.status for entry in entries)
            leaderboard.append(
                LeaderboardEntry(
                    rank=player.final_rank,
                    user=ResultUser(id=user.id, display_name=user.display_name),
                    score=player.final_score,
                    correct=counts[AnswerStatus.CORRECT],
                    partial=counts[AnswerStatus.PARTIAL],
                    wrong=counts[AnswerStatus.WRONG],
                    no_answer=counts[AnswerStatus.NO_ANSWER],
                    avg_time_ms=average_time(entries),
                )
            )
            cumulative.append(
                ScoreSeries(
                    user_id=user.id,
                    points=list(accumulate(entry.score for entry in entries)),
                )
            )

        return RoomResults(
            room=room_details(room),
            leaderboard=leaderboard,
            rounds=rounds,
            series=ResultSeries(cumulative_score=cumulative),
        )


def get_results(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ResultsService:
    return ResultsService(session, request.app.state.cache)


Results = Annotated[ResultsService, Depends(get_results)]
