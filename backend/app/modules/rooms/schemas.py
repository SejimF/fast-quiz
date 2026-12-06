from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.game.schemas import AcceptedAnswer, CurrentRound, PersonalResult
from app.modules.rooms.models import InviteStatus
from app.modules.rooms.status import RoomStatus


class RoomCreate(BaseModel):
    quiz_id: UUID


class RoomSettings(BaseModel):
    title: str
    default_time_limit_sec: int
    shuffle_questions: bool
    shuffle_options: bool


class LobbyPlayer(BaseModel):
    id: UUID
    display_name: str
    is_ready: bool


class RoomSummary(BaseModel):
    id: UUID
    code: str
    status: RoomStatus
    quiz_title: str


class RoomState(BaseModel):
    id: UUID
    quiz_id: UUID
    host_id: UUID
    code: str
    status: RoomStatus
    settings: RoomSettings
    players: list[LobbyPlayer]
    countdown_starts_at: datetime | None
    current_round: CurrentRound | None = None
    seq: int


class RoomPlayerState(RoomState):
    server_time: datetime | None = None
    my_answer: AcceptedAnswer | None = None
    my_result: PersonalResult | None = None


class JoinRoom(BaseModel):
    code: str


class ReadyRequest(BaseModel):
    ready: bool


class InviteCreate(BaseModel):
    user_ids: list[UUID] = Field(min_length=1, max_length=100)


class InviteHost(BaseModel):
    id: UUID
    display_name: str


class InviteSummary(BaseModel):
    id: UUID
    room_id: UUID
    code: str
    quiz_title: str
    host: InviteHost
    status: InviteStatus
