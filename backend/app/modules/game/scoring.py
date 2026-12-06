from dataclasses import dataclass
from fractions import Fraction
from uuid import UUID


@dataclass(frozen=True)
class Standing:
    user_id: UUID
    score: int
    correct_time_ms: int


def score_answer(points: int, limit_ms: int, elapsed_ms: int, ratio: Fraction) -> int:
    elapsed = min(limit_ms, max(0, elapsed_ms))
    value = points * ratio * (1 - Fraction(elapsed, 2 * limit_ms))
    return int(value + Fraction(1, 2))


def rank_players(standings: list[Standing]) -> list[Standing]:
    return sorted(
        standings, key=lambda player: (-player.score, player.correct_time_ms, player.user_id)
    )
