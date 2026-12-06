from uuid import UUID

from fastapi import APIRouter

from app.modules.auth.dependencies import CurrentUser
from app.modules.rooms.schemas import JoinRoom, ReadyRequest, RoomCreate, RoomState, RoomSummary
from app.modules.rooms.service import Rooms

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.post("", status_code=201)
async def create_room(data: RoomCreate, user: CurrentUser, rooms: Rooms) -> RoomState:
    return await rooms.create(user.id, data.quiz_id)


@router.get("/by-code/{code}")
async def by_code(code: str, user: CurrentUser, rooms: Rooms) -> RoomSummary:
    return await rooms.by_code(code)


@router.get("/{room_id}")
async def get_room(room_id: UUID, user: CurrentUser, rooms: Rooms) -> RoomState:
    return await rooms.get(room_id, user.id)


@router.post("/{room_id}/join")
async def join_room(room_id: UUID, data: JoinRoom, user: CurrentUser, rooms: Rooms) -> RoomState:
    return await rooms.join(room_id, user.id, data.code)


@router.post("/{room_id}/ready")
async def ready(room_id: UUID, data: ReadyRequest, user: CurrentUser, rooms: Rooms) -> RoomState:
    return await rooms.ready(room_id, user.id, data.ready)


@router.post("/{room_id}/leave")
async def leave(room_id: UUID, user: CurrentUser, rooms: Rooms) -> RoomState:
    return await rooms.leave(room_id, user.id)


@router.delete("/{room_id}/players/{user_id}")
async def kick(room_id: UUID, user_id: UUID, user: CurrentUser, rooms: Rooms) -> RoomState:
    return await rooms.kick(room_id, user.id, user_id)
