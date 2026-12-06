from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.modules.game.models import Answer, RoomRound
from app.modules.rooms.models import Room, RoomPlayer
from app.modules.rooms.status import RoomStatus


class GameRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def due_room(self, now: datetime) -> Room | None:
        return await self.session.scalar(
            select(Room)
            .where(
                Room.status.in_([RoomStatus.COUNTDOWN, RoomStatus.IN_PROGRESS]),
                Room.next_action_at <= now,
            )
            .order_by(Room.next_action_at, Room.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )

    async def round(
        self, room_id: UUID, index: int, *, lock: bool = False, include_snapshot: bool = True
    ) -> RoomRound | None:
        statement = select(RoomRound).where(RoomRound.room_id == room_id, RoomRound.index == index)
        if not include_snapshot:
            statement = statement.options(defer(RoomRound.question_snapshot))
        if lock:
            statement = statement.with_for_update()
        return await self.session.scalar(statement.execution_options(populate_existing=True))

    async def answer(self, round_id: UUID, user_id: UUID) -> Answer | None:
        return await self.session.scalar(
            select(Answer).where(Answer.round_id == round_id, Answer.user_id == user_id)
        )

    async def round_answers(self, round_id: UUID) -> Sequence[Answer]:
        return (await self.session.scalars(select(Answer).where(Answer.round_id == round_id))).all()

    async def round_ids(self, room_id: UUID) -> Sequence[UUID]:
        return (
            await self.session.scalars(select(RoomRound.id).where(RoomRound.room_id == room_id))
        ).all()

    async def room_answers(self, room_id: UUID, through_index: int) -> Sequence[Answer]:
        statement = (
            select(Answer)
            .join(RoomRound, Answer.round_id == RoomRound.id)
            .where(Answer.room_id == room_id, RoomRound.index <= through_index)
        )
        return (await self.session.scalars(statement)).all()

    async def players(self, room_id: UUID) -> Sequence[RoomPlayer]:
        return (
            await self.session.scalars(select(RoomPlayer).where(RoomPlayer.room_id == room_id))
        ).all()

    async def participants(self, room: Room) -> Sequence[RoomPlayer]:
        recorded_ids = room.settings.get("player_ids")
        statement = select(RoomPlayer).where(
            RoomPlayer.room_id == room.id, RoomPlayer.kicked.is_(False)
        )
        if isinstance(recorded_ids, list):
            statement = statement.where(
                RoomPlayer.user_id.in_([UUID(str(user_id)) for user_id in recorded_ids])
            )
        return (await self.session.scalars(statement)).all()
