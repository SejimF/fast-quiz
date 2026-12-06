import secrets
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cache_keys, db
from app.core.cache import Cache, invalidate_after_commit
from app.core.clock import Clock
from app.core.db import get_session
from app.core.errors import AppError, validation_error
from app.modules.quizzes.service import QuizzesService, get_quizzes_service
from app.modules.realtime.service import Realtime, RealtimeService
from app.modules.rooms.models import Room, RoomPlayer
from app.modules.rooms.repository import RoomsRepository
from app.modules.rooms.schemas import RoomSettings, RoomState, RoomSummary
from app.modules.rooms.status import RoomStatus, require_transition

_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class RoomsService:
    def __init__(
        self, session: AsyncSession, clock: Clock, quizzes: QuizzesService,
        cache: Cache, realtime: RealtimeService, max_players: int,
    ) -> None:
        self.session = session
        self.repo = RoomsRepository(session)
        self.clock = clock
        self.quizzes = quizzes
        self.cache = cache
        self.realtime = realtime
        self.max_players = max_players

    async def create(self, host_id: UUID, quiz_id: UUID) -> RoomState:
        quiz = await self.quizzes.get(host_id, quiz_id)
        if not quiz.questions:
            raise validation_error({"quiz_id": "Quiz must have at least one question"})
        settings = RoomSettings.model_validate(quiz, from_attributes=True)
        for _ in range(10):
            code = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(6))
            room = await self.repo.create(
                quiz_id=quiz_id,
                host_id=host_id,
                code=code,
                settings=settings.model_dump(mode="json"),
                last_activity_at=self.clock.now(),
            )
            if room is not None:
                self.session.add(RoomPlayer(room_id=room.id, user_id=host_id))
                await db.commit(self.session)
                return await self._state(room)
        raise AppError("SERVICE_UNAVAILABLE", "Could not allocate a room code", status_code=503)

    async def require_room(self, room_id: UUID, *, lock: bool = False) -> Room:
        room = await self.repo.get(room_id, lock=lock)
        if room is None:
            raise AppError("NOT_FOUND", "Room not found", status_code=404)
        return room

    async def get(self, room_id: UUID, user_id: UUID) -> RoomState:
        room = await self.require_room(room_id)
        if await self.repo.player(room_id, user_id) is None:
            raise AppError("FORBIDDEN", "Room membership required", status_code=403)
        return await self.cache.get_or_load(
            cache_keys.room_state(room_id), 3600, lambda: self._state(room), RoomState
        )

    async def join(self, room_id: UUID, user_id: UUID, code: str) -> RoomState:
        room = await self.require_room(room_id, lock=True)
        if room.code != code.strip().upper():
            raise AppError("NOT_FOUND", "Room not found", status_code=404)
        await self._join(room, user_id)
        return await self._save(room)

    async def _join(self, room: Room, user_id: UUID) -> None:
        self._require_lobby(room)
        player = await self.repo.player(room.id, user_id)
        if player is not None and player.kicked:
            raise AppError("FORBIDDEN", "Player was removed from the room", status_code=403)
        if player is not None and player.left_at is None:
            return
        if len(await self.repo.players(room.id)) >= self.max_players:
            raise AppError("ROOM_FULL", "Room is full", status_code=409)
        now = self.clock.now()
        if player is None:
            self.session.add(RoomPlayer(room_id=room.id, user_id=user_id, joined_at=now))
        else:
            player.left_at = None
            player.is_ready = False
            player.joined_at = now
        await self.session.flush()
        joined = next(item for item in await self.repo.players(room.id) if item.id == user_id)
        self._event(room, "lobby.player_joined", {"user": joined.model_dump(mode="json", exclude={"is_ready"})})

    async def ready(self, room_id: UUID, user_id: UUID, value: bool) -> RoomState:
        room = await self.require_room(room_id, lock=True)
        self._require_lobby(room)
        player = await self._active_player(room, user_id)
        if player.is_ready != value:
            player.is_ready = value
            await self.session.flush()
            players = await self.repo.players(room.id)
            self._event(room, "lobby.ready_changed", {
                "user_id": str(user_id), "is_ready": value,
                "ready_count": sum(item.is_ready for item in players), "total": len(players),
            })
        return await self._save(room)

    async def leave(self, room_id: UUID, user_id: UUID) -> RoomState:
        room = await self.require_room(room_id, lock=True)
        self._require_lobby(room)
        await self._remove(room, user_id, kicked=False)
        if room.host_id == user_id:
            self._cancel(room, "host_left")
        return await self._save(room)

    async def kick(self, room_id: UUID, host_id: UUID, user_id: UUID) -> RoomState:
        room = await self.require_room(room_id, lock=True)
        self._require_host(room, host_id)
        self._require_lobby(room)
        if user_id == host_id:
            raise AppError("FORBIDDEN", "Host cannot kick themselves", status_code=403)
        await self._remove(room, user_id, kicked=True)
        return await self._save(room)

    async def _remove(self, room: Room, user_id: UUID, *, kicked: bool) -> None:
        player = await self._active_player(room, user_id)
        player.left_at = self.clock.now()
        player.kicked = kicked
        player.is_ready = False
        self._event(room, "lobby.player_left", {"user_id": str(user_id), "reason": "kicked" if kicked else "left"})

    @staticmethod
    def _require_lobby(room: Room) -> None:
        if room.status != RoomStatus.LOBBY:
            raise AppError("ROOM_NOT_IN_LOBBY", "Room is not in the lobby", status_code=409)

    @staticmethod
    def _require_host(room: Room, user_id: UUID) -> None:
        if room.host_id != user_id:
            raise AppError("FORBIDDEN", "Host permission required", status_code=403)

    async def _active_player(self, room: Room, user_id: UUID) -> RoomPlayer:
        player = await self.repo.player(room.id, user_id)
        if player is None or player.left_at is not None:
            raise AppError("FORBIDDEN", "Active room membership required", status_code=403)
        return player

    def _cancel(self, room: Room, reason: str) -> None:
        require_transition(room.status, RoomStatus.CANCELLED)
        room.status = RoomStatus.CANCELLED
        room.finished_at = self.clock.now()
        self._event(room, "game.cancelled", {"reason": reason})

    def _event(self, room: Room, event_type: str, data: dict[str, Any]) -> None:
        invalidate_after_commit(self.session, self.cache, cache_keys.room_state(room.id))
        room.event_seq += 1
        self.realtime.publish_after_commit(
            self.session, f"room:{room.id}", event_type, data, seq=room.event_seq,
        )

    async def _save(self, room: Room) -> RoomState:
        room.last_activity_at = self.clock.now()
        await self.session.flush()
        snapshot = await self._state(room)
        await db.commit(self.session)
        return snapshot

    async def by_code(self, code: str) -> RoomSummary:
        room = await self.repo.by_code(code.strip().upper())
        if room is None:
            raise AppError("NOT_FOUND", "Room not found", status_code=404)
        return RoomSummary(
            id=room.id,
            code=room.code,
            status=room.status,
            quiz_title=RoomSettings.model_validate(room.settings).title,
        )

    async def _state(self, room: Room) -> RoomState:
        return RoomState(
            id=room.id,
            quiz_id=room.quiz_id,
            host_id=room.host_id,
            code=room.code,
            status=room.status,
            settings=RoomSettings.model_validate(room.settings),
            players=await self.repo.players(room.id),
            countdown_starts_at=room.countdown_starts_at,
            seq=room.event_seq,
        )


def get_rooms_service(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    quizzes: Annotated[QuizzesService, Depends(get_quizzes_service)],
    realtime: Realtime,
) -> RoomsService:
    state = request.app.state
    return RoomsService(session, state.clock, quizzes, state.cache, realtime, state.settings.room_max_players)


Rooms = Annotated[RoomsService, Depends(get_rooms_service)]
