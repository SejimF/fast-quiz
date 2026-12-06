from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.rooms.models import InviteStatus, Room, RoomInvite, RoomPlayer
from app.modules.rooms.schemas import LobbyPlayer
from app.modules.rooms.status import RoomStatus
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

    async def idle_room(self, cutoff: datetime) -> Room | None:
        statement = (
            select(Room)
            .where(Room.status == RoomStatus.LOBBY, Room.last_activity_at <= cutoff)
            .order_by(Room.last_activity_at, Room.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        return await self.session.scalar(statement)

    async def users(self, user_ids: set[UUID]) -> set[UUID]:
        return set(await self.session.scalars(select(User.id).where(User.id.in_(user_ids))))

    async def add_invite(self, room: Room, user_id: UUID) -> RoomInvite | None:
        statement = (
            insert(RoomInvite)
            .values(room_id=room.id, user_id=user_id, invited_by=room.host_id)
            .on_conflict_do_nothing(index_elements=["room_id", "user_id"])
            .returning(RoomInvite)
        )
        return await self.session.scalar(statement)

    async def invite(self, invite_id: UUID) -> RoomInvite | None:
        return await self.session.get(RoomInvite, invite_id, populate_existing=True)

    async def inbox(self, user_id: UUID) -> list[tuple[RoomInvite, Room, User]]:
        statement = (
            select(RoomInvite, Room, User)
            .join(Room, RoomInvite.room_id == Room.id)
            .join(User, RoomInvite.invited_by == User.id)
            .where(
                RoomInvite.user_id == user_id,
                RoomInvite.status == InviteStatus.PENDING,
                Room.status == RoomStatus.LOBBY,
            )
            .order_by(RoomInvite.created_at.desc(), RoomInvite.id.desc())
        )
        return [
            (invite, room, host) for invite, room, host in await self.session.execute(statement)
        ]
