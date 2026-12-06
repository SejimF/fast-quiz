from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Text, UniqueConstraint, false, func, text
from sqlalchemy.dialects.postgresql import ENUM, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.modules.rooms.status import RoomStatus


class InviteStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    quiz_id: Mapped[UUID] = mapped_column(ForeignKey("quizzes.id"))
    host_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    code: Mapped[str] = mapped_column(Text, unique=True)
    status: Mapped[RoomStatus] = mapped_column(
        ENUM(RoomStatus, name="room_status", values_callable=lambda enum: [e.value for e in enum]),
        server_default="lobby",
    )
    settings: Mapped[dict[str, object]] = mapped_column(JSONB)
    current_round_index: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    countdown_starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_action_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    event_seq: Mapped[int] = mapped_column(server_default="0")


class RoomInvite(Base):
    __tablename__ = "room_invites"
    __table_args__ = (
        UniqueConstraint("room_id", "user_id"),
        Index("ix_room_invites_user_status", "user_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    room_id: Mapped[UUID] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    invited_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    status: Mapped[InviteStatus] = mapped_column(
        ENUM(
            InviteStatus, name="invite_status", values_callable=lambda enum: [e.value for e in enum]
        ),
        server_default="pending",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RoomPlayer(Base):
    __tablename__ = "room_players"

    room_id: Mapped[UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    is_ready: Mapped[bool] = mapped_column(server_default=false())
    kicked: Mapped[bool] = mapped_column(server_default=false())
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    final_score: Mapped[int | None]
    final_rank: Mapped[int | None]
