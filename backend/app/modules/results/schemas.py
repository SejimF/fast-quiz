from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel

from app.modules.game.schemas import PublicQuestion


class AnswerStatus(StrEnum):
    CORRECT = "correct"
    PARTIAL = "partial"
    WRONG = "wrong"
    NO_ANSWER = "no_answer"


class ResultUser(BaseModel):
    id: UUID
    display_name: str


class FinishedRoom(BaseModel):
    id: UUID
    quiz_title: str
    started_at: datetime
    finished_at: datetime


class HistoryItem(FinishedRoom):
    rank: int
    score: int


class LeaderboardEntry(BaseModel):
    rank: int
    user: ResultUser
    score: int
    correct: int
    partial: int
    wrong: int
    no_answer: int
    avg_time_ms: int | None


class ResultQuestion(PublicQuestion):
    correct: list[str]
    explanation: str | None


class ResultAnswer(BaseModel):
    user_id: UUID
    status: AnswerStatus
    value: list[UUID] | str | None
    time_ms: int | None
    score: int


class RoundStats(BaseModel):
    correct_ratio: float
    avg_time_ms: int | None


class ResultRound(BaseModel):
    index: int
    question: ResultQuestion
    answers: list[ResultAnswer]
    stats: RoundStats


class ScoreSeries(BaseModel):
    user_id: UUID
    points: list[int]


class ResultSeries(BaseModel):
    cumulative_score: list[ScoreSeries]


class RoomResults(BaseModel):
    room: FinishedRoom
    leaderboard: list[LeaderboardEntry]
    rounds: list[ResultRound]
    series: ResultSeries
