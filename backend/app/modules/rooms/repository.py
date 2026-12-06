from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.rooms.models import Room, RoomPlayer
from app.modules.rooms.schemas import LobbyPlayer
from app.modules.users.models import User


class RoomsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, **values: object) -> Room | None:
        statement = insert(Room).values(**values).on_conflict_do_nothing(index_elements=["code"])
        return await self.session.scalar(statement.returning(Room))

    async def get(self, room_id: UUID, *, lock: bool = False) -> Room | None:
        statement = select(Room).where(Room.id == room_id)
        if lock:
            statement = statement.with_for_update()
        return await self.session.scalar(statement.execution_options(populate_existing=True))

    async def by_code(self, code: str) -> Room | None:
        return await self.session.scalar(select(Room).where(Room.code == code))

    async def player(self, room_id: UUID, user_id: UUID) -> RoomPlayer | None:
        return await self.session.get(RoomPlayer, (room_id, user_id), populate_existing=True)

    async def players(self, room_id: UUID) -> list[LobbyPlayer]:
        statement = (
            select(User.id, User.display_name, RoomPlayer.is_ready)
            .join(RoomPlayer, RoomPlayer.user_id == User.id)
            .where(RoomPlayer.room_id == room_id, RoomPlayer.left_at.is_(None))
            .order_by(RoomPlayer.joined_at, User.id)
        )
        return [
            LobbyPlayer(id=user_id, display_name=name, is_ready=ready)
            for user_id, name, ready in await self.session.execute(statement)
        ]
