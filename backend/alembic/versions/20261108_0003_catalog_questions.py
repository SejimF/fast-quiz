"""catalog and questions

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-08

"""

import uuid
from collections.abc import Sequence
from datetime import datetime

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

question_type = postgresql.ENUM("single", "multiple", "text", name="question_type")


def _uuid_pk() -> sa.Column[uuid.UUID]:
    return sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), primary_key=True)


def _now(name: str) -> sa.Column[datetime]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS fuzzystrmatch")
    question_type.create(op.get_bind())

    op.create_table(
        "categories",
        _uuid_pk(),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False, unique=True),
        sa.Column("is_system", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        _now("created_at"),
    )
    # Hybrid autocomplete (decisions.md): substring search over slug.
    op.execute("CREATE INDEX categories_slug_trgm ON categories USING gin (slug gin_trgm_ops)")

    op.create_table(
        "tags",
        _uuid_pk(),
        sa.Column("name", postgresql.CITEXT(), nullable=False, unique=True),
    )

    op.create_table(
        "questions",
        _uuid_pk(),
        sa.Column(
            "author_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("type", postgresql.ENUM(name="question_type", create_type=False), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text()),
        sa.Column("category_id", sa.Uuid(), sa.ForeignKey("categories.id", ondelete="SET NULL")),
        sa.Column("is_public", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("points", sa.Integer(), server_default="1000", nullable=False),
        sa.Column("time_limit_sec", sa.Integer()),
        sa.Column("text_check", postgresql.JSONB()),
        sa.Column(
            "source_question_id", sa.Uuid(), sa.ForeignKey("questions.id", ondelete="SET NULL")
        ),
        _now("created_at"),
        _now("updated_at"),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("points > 0", name="questions_points_positive"),
        sa.CheckConstraint("time_limit_sec BETWEEN 5 AND 300", name="questions_time_limit_range"),
    )
    op.create_index(
        "ix_questions_author_id",
        "questions",
        ["author_id"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.execute(
        "CREATE INDEX ix_questions_public_category ON questions (category_id, created_at DESC) "
        "WHERE is_public AND deleted_at IS NULL"
    )
    op.execute("CREATE INDEX questions_text_trgm ON questions USING gin (text gin_trgm_ops)")

    op.create_table(
        "question_options",
        _uuid_pk(),
        sa.Column(
            "question_id",
            sa.Uuid(),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
    )
    op.create_index("ix_question_options_question_id", "question_options", ["question_id"])

    op.create_table(
        "question_text_answers",
        _uuid_pk(),
        sa.Column(
            "question_id",
            sa.Uuid(),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("normalized", sa.Text(), nullable=False),
    )
    op.create_index(
        "ix_question_text_answers_question_id", "question_text_answers", ["question_id"]
    )

    op.create_table(
        "question_tags",
        sa.Column(
            "question_id",
            sa.Uuid(),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "tag_id", sa.Uuid(), sa.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True
        ),
    )
    op.create_index("ix_question_tags_tag_id", "question_tags", ["tag_id"])


def downgrade() -> None:
    op.drop_table("question_tags")
    op.drop_table("question_text_answers")
    op.drop_table("question_options")
    op.drop_table("questions")
    op.drop_table("tags")
    op.drop_table("categories")
    question_type.drop(op.get_bind())
