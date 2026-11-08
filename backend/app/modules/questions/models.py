from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, Text, false, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.modules.questions.schemas import QuestionType

question_type_enum = Enum(
    QuestionType,
    name="question_type",
    values_callable=lambda members: [member.value for member in members],
    create_type=False,
)


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    author_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    type: Mapped[QuestionType] = mapped_column(question_type_enum)
    text: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str | None] = mapped_column(Text)
    category_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL")
    )
    is_public: Mapped[bool] = mapped_column(Boolean, server_default=false())
    points: Mapped[int] = mapped_column(Integer, server_default="1000")
    time_limit_sec: Mapped[int | None] = mapped_column(Integer)
    text_check: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    source_question_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("questions.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    options: Mapped[list["QuestionOption"]] = relationship(
        order_by="QuestionOption.position", cascade="all, delete-orphan", passive_deletes=True
    )
    text_answers: Mapped[list["QuestionTextAnswer"]] = relationship(
        order_by="QuestionTextAnswer.id", cascade="all, delete-orphan", passive_deletes=True
    )
    tag_links: Mapped[list["QuestionTag"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )


class QuestionOption(Base):
    __tablename__ = "question_options"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    question_id: Mapped[UUID] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(Text)
    is_correct: Mapped[bool] = mapped_column(Boolean, server_default=false())
    position: Mapped[int] = mapped_column(Integer)


class QuestionTextAnswer(Base):
    __tablename__ = "question_text_answers"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    question_id: Mapped[UUID] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"))
    answer: Mapped[str] = mapped_column(Text)
    normalized: Mapped[str] = mapped_column(Text)


class QuestionTag(Base):
    """Link table owned by the questions module; tag names live in catalog."""

    __tablename__ = "question_tags"

    question_id: Mapped[UUID] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[UUID] = mapped_column(
        ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True
    )
