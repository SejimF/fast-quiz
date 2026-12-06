from collections import defaultdict
from collections.abc import Sequence
from uuid import UUID

from app.modules.game.models import Answer, RoomRound
from app.modules.game.repository import GameRepository
from app.modules.game.schemas import CurrentRound, PersonalResult, QuestionSnapshot, RoundReview
from app.modules.game.scoring import Standing, rank_players
from app.modules.rooms.models import Room, RoomPlayer


def standings(players: Sequence[RoomPlayer], answers: Sequence[Answer]) -> list[Standing]:
    totals: defaultdict[UUID, int] = defaultdict(int)
    correct_times: defaultdict[UUID, int] = defaultdict(int)
    for answer in answers:
        totals[answer.user_id] += answer.score
        if answer.is_correct:
            correct_times[answer.user_id] += answer.response_time_ms
    return rank_players(
        [
            Standing(player.user_id, totals[player.user_id], correct_times[player.user_id])
            for player in players
        ]
    )


def results(
    ranking: list[Standing], answers: Sequence[Answer]
) -> list[tuple[Standing, PersonalResult]]:
    by_player = {answer.user_id: answer for answer in answers}
    return [
        (
            entry,
            PersonalResult(
                is_correct=answer.is_correct if (answer := by_player.get(entry.user_id)) else False,
                score=answer.score if answer else 0,
                total_score=entry.score,
                rank=rank,
            ),
        )
        for rank, entry in enumerate(ranking, start=1)
    ]


def review(room: Room, round_: RoomRound) -> RoundReview:
    snapshot = QuestionSnapshot.model_validate(round_.question_snapshot)
    return RoundReview(
        correct=snapshot.correct_values(),
        explanation=snapshot.explanation,
        next_at=room.next_action_at,
    )


async def public_round(repo: GameRepository, room: Room, active: set[UUID]) -> CurrentRound | None:
    if room.current_round_index is None:
        return None
    round_ = await repo.round(room.id, room.current_round_index)
    if round_ is None:
        return None
    snapshot = QuestionSnapshot.model_validate(round_.question_snapshot)
    plan = room.settings.get("question_ids")
    return CurrentRound(
        index=round_.index,
        total=len(plan) if isinstance(plan, list) else 1,
        question=snapshot.public(),
        started_at=round_.started_at,
        deadline_at=round_.deadline_at,
        answered_count=sum(
            answer.user_id in active for answer in await repo.round_answers(round_.id)
        ),
        player_total=len(active),
        review=review(room, round_) if round_.ended_at is not None else None,
    )
