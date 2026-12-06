from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.modules.auth.dependencies import CurrentUser
from app.modules.game.schemas import AcceptedAnswer, AnswerInput
from app.modules.game.service import Game
from app.modules.quizzes.service import QuizzesService, get_quizzes_service
from app.modules.realtime.schemas import RealtimeToken
from app.modules.results.schemas import HistoryItem, RoomResults
from app.modules.results.service import Results
from app.modules.rooms.schemas import (
    InviteCreate,
    InviteSummary,
    JoinRoom,
    ReadyRequest,
    RoomCreate,
    RoomPlayerState,
    RoomState,
    RoomSummary,
)
from app.modules.rooms.service import Rooms

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.post("", status_code=201)
async def create_room(
    data: RoomCreate,
    user: CurrentUser,
    rooms: Rooms,
    quizzes: Annotated[QuizzesService, Depends(get_quizzes_service)],
) -> RoomState:
    return await rooms.create(user.id, data.quiz_id, quizzes)


@router.get("/by-code/{code}")
async def by_code(code: str, user: CurrentUser, rooms: Rooms) -> RoomSummary:
    return await rooms.by_code(code)


@router.get("/history")
async def history(user: CurrentUser, results: Results) -> list[HistoryItem]:
    return await results.history(user.id)


@router.get("/{room_id}/results")
async def room_results(room_id: UUID, user: CurrentUser, results: Results) -> RoomResults:
    return await results.get(room_id, user.id)


@router.get("/{room_id}", response_model_exclude_unset=True)
async def get_room(room_id: UUID, user: CurrentUser, rooms: Rooms) -> RoomPlayerState:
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


@router.post("/{room_id}/start")
async def start(room_id: UUID, user: CurrentUser, rooms: Rooms) -> RoomState:
    return await rooms.start(room_id, user.id)


@router.post("/{room_id}/cancel")
async def cancel(room_id: UUID, user: CurrentUser, rooms: Rooms) -> RoomState:
    return await rooms.cancel(room_id, user.id)


@router.get("/{room_id}/subscription-token")
async def subscription_token(room_id: UUID, user: CurrentUser, rooms: Rooms) -> RealtimeToken:
    return RealtimeToken(token=await rooms.subscription_token(room_id, user.id))


@router.post("/{room_id}/invites")
async def invite(
    room_id: UUID, data: InviteCreate, user: CurrentUser, rooms: Rooms
) -> list[InviteSummary]:
    return await rooms.invite(room_id, user, data.user_ids)


invites_router = APIRouter(prefix="/invites", tags=["invites"])


@invites_router.get("")
async def inbox(user: CurrentUser, rooms: Rooms) -> list[InviteSummary]:
    return await rooms.inbox(user.id)


@invites_router.post("/{invite_id}/accept")
async def accept(invite_id: UUID, user: CurrentUser, rooms: Rooms) -> RoomState:
    return await rooms.accept(invite_id, user.id)


@invites_router.post("/{invite_id}/decline", status_code=204)
async def decline(invite_id: UUID, user: CurrentUser, rooms: Rooms) -> None:
    await rooms.decline(invite_id, user.id)


@router.post("/{room_id}/rounds/{index}/answer")
async def answer(
    room_id: UUID,
    index: int,
    data: AnswerInput,
    user: CurrentUser,
    game: Game,
) -> AcceptedAnswer:
    return await game.submit(room_id, index, user.id, data)
