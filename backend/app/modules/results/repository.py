from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.game.models import Answer, RoomRound
from app.modules.rooms.models import Room, RoomPlayer
from app.modules.rooms.status import RoomStatus
from app.modules.users.models import User


class ResultsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def room(self, room_id: UUID) -> Room | None:
        return await self.session.get(Room, room_id)

    async def member(self, room_id: UUID, user_id: UUID) -> RoomPlayer | None:
        return await self.session.get(RoomPlayer, (room_id, user_id))

    async def players(self, room_id: UUID) -> list[tuple[RoomPlayer, User]]:
        rows = await self.session.execute(
            select(RoomPlayer, User)
            .join(User, User.id == RoomPlayer.user_id)
            .where(
                RoomPlayer.room_id == room_id,
                RoomPlayer.final_rank.is_not(None),
                RoomPlayer.kicked.is_(False),
            )
            .order_by(RoomPlayer.final_rank, RoomPlayer.user_id)
        )
        return [(player, user) for player, user in rows]

    async def rounds(self, room_id: UUID) -> Sequence[RoomRound]:
        return (
            await self.session.scalars(
                select(RoomRound).where(RoomRound.room_id == room_id).order_by(RoomRound.index)
            )
        ).all()

    async def answers(self, room_id: UUID) -> Sequence[Answer]:
        return (await self.session.scalars(select(Answer).where(Answer.room_id == room_id))).all()

    async def history(self, user_id: UUID) -> list[tuple[Room, RoomPlayer]]:
        rows = await self.session.execute(
            select(Room, RoomPlayer)
            .join(RoomPlayer, RoomPlayer.room_id == Room.id)
            .where(
                RoomPlayer.user_id == user_id,
                RoomPlayer.final_rank.is_not(None),
                RoomPlayer.kicked.is_(False),
                Room.status == RoomStatus.FINISHED,
            )
            .order_by(Room.finished_at.desc(), Room.id.desc())
        )
        return [(room, player) for room, player in rows]
