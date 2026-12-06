import random
import secrets
from datetime import timedelta
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cache_keys, db
from app.core.cache import Cache, invalidate_after_commit
from app.core.clock import Clock
from app.core.db import get_session
from app.core.errors import AppError, validation_error
from app.modules.game.repository import GameRepository
from app.modules.game.schemas import AcceptedAnswer
from app.modules.game.snapshots import snapshot_questions
from app.modules.game.views import public_round, results, standings
from app.modules.quizzes.repository import QuizzesRepository
from app.modules.quizzes.service import QuizzesService
from app.modules.realtime.service import Realtime, RealtimeService, personal_channel
from app.modules.rooms.models import InviteStatus, Room, RoomInvite, RoomPlayer
from app.modules.rooms.repository import RoomsRepository
from app.modules.rooms.schemas import (
    InviteHost,
    InviteSummary,
    RoomPlayerState,
    RoomSettings,
    RoomState,
    RoomSummary,
)
from app.modules.rooms.status import RoomStatus, require_transition
from app.modules.users.models import User
from app.modules.users.schemas import UserPublic

_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class RoomsService:
    def __init__(
        self,
        session: AsyncSession,
        clock: Clock,
        cache: Cache,
        realtime: RealtimeService,
        max_players: int,
    ) -> None:
        self.session = session
        self.repo = RoomsRepository(session)
        self.clock = clock
        self.cache = cache
        self.realtime = realtime
        self.max_players = max_players

    async def expire_idle(self) -> bool:
        room = await self.repo.idle_room(self.clock.now() - timedelta(hours=24))
        if room is None:
            return False
        self.cancel_room(room, "idle_timeout")
        await db.commit(self.session)
        return True

    async def create(self, host_id: UUID, quiz_id: UUID, quizzes: QuizzesService) -> RoomState:
        quiz = await quizzes.get(host_id, quiz_id)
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
                self.session.add(
                    RoomPlayer(room_id=room.id, user_id=host_id, joined_at=room.last_activity_at)
                )
                await db.commit(self.session)
                return await self._state(room)
        raise AppError("SERVICE_UNAVAILABLE", "Could not allocate a room code", status_code=503)

    async def require_room(self, room_id: UUID, *, lock: bool = False) -> Room:
        room = await self.repo.get(room_id, lock=lock)
        if room is None:
            raise AppError("NOT_FOUND", "Room not found", status_code=404)
        return room

    async def get(self, room_id: UUID, user_id: UUID) -> RoomPlayerState:
        room = await self.require_room(room_id)
        if await self.repo.player(room_id, user_id) is None:
            raise AppError("FORBIDDEN", "Room membership required", status_code=403)
        key = cache_keys.room_state(room_id)
        snapshot = await self.cache.get_or_load(key, 3600, lambda: self._state(room), RoomState)
        if snapshot.seq < room.event_seq:
            # A reader that raced a commit may have populated the cache after eviction.
            await self.cache.invalidate(key)
            snapshot = await self._state(room)
        response = RoomPlayerState.model_validate(snapshot.model_dump())
        if snapshot.current_round is not None:
            response.server_time = self.clock.now()
            game = GameRepository(self.session)
            round_ = await game.round(room_id, snapshot.current_round.index)
            if round_ is not None:
                answer = await game.answer(round_.id, user_id)
                if answer is not None:
                    response.my_answer = AcceptedAnswer(
                        round_index=round_.index,
                        response_time_ms=answer.response_time_ms,
                    )
                if snapshot.current_round.review is not None:
                    ranking = standings(
                        await game.participants(room),
                        await game.room_answers(room_id, round_.index),
                    )
                    response.my_result = next(
                        (
                            result
                            for entry, result in results(
                                ranking, await game.round_answers(round_.id)
                            )
                            if entry.user_id == user_id
                        ),
                        None,
                    )
        return response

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
        self.event(
            room,
            "lobby.player_joined",
            {"user": joined.model_dump(mode="json", exclude={"is_ready"})},
        )

    async def ready(self, room_id: UUID, user_id: UUID, value: bool) -> RoomState:
        room = await self.require_room(room_id, lock=True)
        self._require_lobby(room)
        player = await self._active_player(room, user_id)
        if player.is_ready != value:
            player.is_ready = value
            await self.session.flush()
            players = await self.repo.players(room.id)
            self.event(
                room,
                "lobby.ready_changed",
                {
                    "user_id": str(user_id),
                    "is_ready": value,
                    "ready_count": sum(item.is_ready for item in players),
                    "total": len(players),
                },
            )
        return await self._save(room)

    async def leave(self, room_id: UUID, user_id: UUID) -> RoomState:
        room = await self.require_room(room_id, lock=True)
        if room.status not in {RoomStatus.LOBBY, RoomStatus.COUNTDOWN, RoomStatus.IN_PROGRESS}:
            self._require_lobby(room)
        await self._remove(room, user_id, kicked=False)
        await self.session.flush()
        if room.status == RoomStatus.LOBBY and room.host_id == user_id:
            self.cancel_room(room, "host_left")
        elif not await self.repo.players(room.id):
            self.cancel_room(room, "all_players_left")
        return await self._save(room)

    async def kick(self, room_id: UUID, host_id: UUID, user_id: UUID) -> RoomState:
        room = await self.require_room(room_id, lock=True)
        self._require_host(room, host_id)
        self._require_lobby(room)
        if user_id == host_id:
            raise AppError("FORBIDDEN", "Host cannot kick themselves", status_code=403)
        await self._remove(room, user_id, kicked=True)
        return await self._save(room)

    async def start(self, room_id: UUID, host_id: UUID) -> RoomState:
        room = await self.require_room(room_id, lock=True)
        self._require_host(room, host_id)
        require_transition(room.status, RoomStatus.COUNTDOWN)
        players = await self.repo.players(room.id)
        if not players or not all(player.is_ready for player in players):
            raise AppError("NOT_ALL_READY", "All players must be ready", status_code=409)
        question_ids = await QuizzesRepository(self.session).question_ids(room.quiz_id)
        if not question_ids:
            raise validation_error({"quiz_id": "Quiz must have at least one question"})
        if RoomSettings.model_validate(room.settings).shuffle_questions:
            random.shuffle(question_ids)
        settings = RoomSettings.model_validate(room.settings)
        plan = await snapshot_questions(
            self.session,
            question_ids,
            settings.default_time_limit_sec,
            shuffle_options=settings.shuffle_options,
        )
        if not plan:
            raise validation_error({"quiz_id": "Quiz must have at least one question"})
        room.settings = {
            **room.settings,
            "question_ids": [str(item.id) for item in plan],
            "player_ids": [str(player.id) for player in players],
            "question_plan": [item.model_dump(mode="json") for item in plan],
        }
        room.countdown_starts_at = self.clock.now() + timedelta(seconds=3)
        room.next_action_at = room.countdown_starts_at
        room.status = RoomStatus.COUNTDOWN
        self.event(room, "game.countdown", {"starts_at": room.countdown_starts_at.isoformat()})
        return await self._save(room)

    async def cancel(self, room_id: UUID, host_id: UUID) -> RoomState:
        room = await self.require_room(room_id, lock=True)
        self._require_host(room, host_id)
        self.cancel_room(room, "host_cancelled")
        return await self._save(room)

    async def subscription_token(self, room_id: UUID, user_id: UUID) -> str:
        room = await self.require_room(room_id)
        await self._active_player(room, user_id)
        return self.realtime.subscription_token(user_id, f"room:{room.id}")

    async def invite(
        self, room_id: UUID, host: UserPublic, user_ids: list[UUID]
    ) -> list[InviteSummary]:
        room = await self.require_room(room_id, lock=True)
        self._require_host(room, host.id)
        self._require_lobby(room)
        recipients = set(user_ids) - {host.id}
        if await self.repo.users(recipients) != recipients:
            raise AppError("NOT_FOUND", "Invite recipient not found", status_code=404)
        created = []
        for user_id in sorted(recipients):
            invite = await self.repo.add_invite(room, user_id)
            if invite is None:
                continue
            summary = self._invite_summary(invite, room, host)
            created.append(summary)
            self.realtime.publish_after_commit(
                self.session,
                personal_channel(user_id),
                "invite.received",
                summary.model_dump(mode="json", include={"room_id", "code", "quiz_title", "host"}),
            )
        await self._commit_activity(room)
        return created

    async def inbox(self, user_id: UUID) -> list[InviteSummary]:
        return [
            self._invite_summary(invite, room, host)
            for invite, room, host in await self.repo.inbox(user_id)
        ]

    async def accept(self, invite_id: UUID, user_id: UUID) -> RoomState:
        invite, room = await self._lock_invite(invite_id, user_id, InviteStatus.ACCEPTED)
        await self._join(room, user_id)
        invite.status = InviteStatus.ACCEPTED
        return await self._save(room)

    async def decline(self, invite_id: UUID, user_id: UUID) -> None:
        invite, room = await self._lock_invite(invite_id, user_id, InviteStatus.DECLINED)
        invite.status = InviteStatus.DECLINED
        await self._commit_activity(room)

    async def _lock_invite(
        self,
        invite_id: UUID,
        user_id: UUID,
        target: InviteStatus,
    ) -> tuple[RoomInvite, Room]:
        invite = await self.repo.invite(invite_id)
        if invite is None or invite.user_id != user_id:
            raise AppError("NOT_FOUND", "Invite not found", status_code=404)
        room = await self.require_room(invite.room_id, lock=True)
        await self.session.refresh(invite)
        if invite.status not in {InviteStatus.PENDING, target}:
            raise AppError("FORBIDDEN", "Invite already answered", status_code=403)
        return invite, room

    @staticmethod
    def _invite_summary(invite: RoomInvite, room: Room, host: User | UserPublic) -> InviteSummary:
        return InviteSummary(
            id=invite.id,
            room_id=room.id,
            code=room.code,
            quiz_title=RoomSettings.model_validate(room.settings).title,
            host=InviteHost(id=host.id, display_name=host.display_name),
            status=invite.status,
        )

    async def _remove(self, room: Room, user_id: UUID, *, kicked: bool) -> None:
        player = await self._active_player(room, user_id)
        player.left_at = self.clock.now()
        player.kicked = kicked
        player.is_ready = False
        self.event(
            room,
            "lobby.player_left",
            {"user_id": str(user_id), "reason": "kicked" if kicked else "left"},
        )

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

    def cancel_room(self, room: Room, reason: str) -> None:
        require_transition(room.status, RoomStatus.CANCELLED)
        room.status = RoomStatus.CANCELLED
        room.next_action_at = None
        room.finished_at = self.clock.now()
        self.event(room, "game.cancelled", {"reason": reason})

    def event(self, room: Room, event_type: str, data: dict[str, Any]) -> None:
        self._invalidate(room)
        room.event_seq += 1
        self.realtime.publish_after_commit(
            self.session,
            f"room:{room.id}",
            event_type,
            data,
            seq=room.event_seq,
        )

    def _invalidate(self, room: Room) -> None:
        invalidate_after_commit(self.session, self.cache, cache_keys.room_state(room.id))

    async def _commit_activity(self, room: Room) -> None:
        room.last_activity_at = self.clock.now()
        self._invalidate(room)
        await db.commit(self.session)

    async def _save(self, room: Room) -> RoomState:
        self._invalidate(room)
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
        players = await self.repo.players(room.id)
        return RoomState(
            id=room.id,
            quiz_id=room.quiz_id,
            host_id=room.host_id,
            code=room.code,
            status=room.status,
            settings=RoomSettings.model_validate(room.settings),
            players=players,
            current_round=await public_round(
                GameRepository(self.session), room, {player.id for player in players}
            ),
            countdown_starts_at=room.countdown_starts_at,
            seq=room.event_seq,
        )


def get_rooms_service(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    realtime: Realtime,
) -> RoomsService:
    state = request.app.state
    return RoomsService(
        session, state.clock, state.cache, realtime, state.settings.room_max_players
    )


Rooms = Annotated[RoomsService, Depends(get_rooms_service)]
