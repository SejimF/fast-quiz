from enum import StrEnum

from app.core.errors import AppError


class RoomStatus(StrEnum):
    LOBBY = "lobby"
    COUNTDOWN = "countdown"
    IN_PROGRESS = "in_progress"
    FINISHED = "finished"
    CANCELLED = "cancelled"


_TRANSITIONS = {
    RoomStatus.LOBBY: {RoomStatus.COUNTDOWN, RoomStatus.CANCELLED},
    RoomStatus.COUNTDOWN: {RoomStatus.IN_PROGRESS, RoomStatus.CANCELLED},
    RoomStatus.IN_PROGRESS: {RoomStatus.FINISHED, RoomStatus.CANCELLED},
}


def require_transition(current: RoomStatus, target: RoomStatus) -> None:
    if target not in _TRANSITIONS.get(current, set()):
        raise AppError(
            "ROOM_NOT_IN_LOBBY",
            "Room status does not allow this transition",
            status_code=409,
        )
