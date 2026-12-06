from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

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
    current_round: None = None
    seq: int


class JoinRoom(BaseModel):
    code: str


class ReadyRequest(BaseModel):
    ready: bool
