from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.questions.schemas import QuestionType, TextCheck


class PublicOption(BaseModel):
    id: UUID
    text: str


class SnapshotOption(PublicOption):
    is_correct: bool


class PublicQuestion(BaseModel):
    type: QuestionType
    text: str
    options: list[PublicOption]


class QuestionSnapshot(BaseModel):
    id: UUID
    type: QuestionType
    text: str
    options: list[SnapshotOption]
    text_answers: list[str]
    text_check: TextCheck
    explanation: str | None
    time_limit_sec: int
    points: int

    def public(self) -> PublicQuestion:
        return PublicQuestion(
            type=self.type,
            text=self.text,
            options=[PublicOption(id=item.id, text=item.text) for item in self.options],
        )

    def correct_values(self) -> list[str]:
        if self.type == QuestionType.TEXT:
            return self.text_answers
        return [str(option.id) for option in self.options if option.is_correct]


class RoundCheck(BaseModel):
    snapshot: QuestionSnapshot
    deadline_at: datetime


class AnswerInput(BaseModel):
    option_ids: list[UUID] | None = Field(default=None, min_length=1, max_length=100)
    text: str | None = Field(default=None, max_length=2000)


class AcceptedAnswer(BaseModel):
    round_index: int
    response_time_ms: int


class RoundReview(BaseModel):
    correct: list[str]
    explanation: str | None
    next_at: datetime | None


class PersonalResult(BaseModel):
    is_correct: bool
    score: int
    total_score: int
    rank: int


class CurrentRound(BaseModel):
    index: int
    total: int
    question: PublicQuestion
    started_at: datetime
    deadline_at: datetime
    answered_count: int
    player_total: int
    review: RoundReview | None = None
