"""Add persistent rounds, answers, and room timer state."""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE rooms ADD COLUMN next_action_at timestamptz")
    op.execute("UPDATE rooms SET next_action_at = countdown_starts_at WHERE status = 'countdown'")
    op.create_index("ix_rooms_next_action_at", "rooms", ["next_action_at"])
    op.execute("""
        CREATE TABLE room_rounds (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            room_id uuid NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
            index integer NOT NULL,
            question_id uuid REFERENCES questions(id) ON DELETE SET NULL,
            question_snapshot jsonb NOT NULL,
            started_at timestamptz NOT NULL,
            deadline_at timestamptz NOT NULL,
            ended_at timestamptz,
            UNIQUE (room_id, index)
        )
    """)
    op.create_index("ix_room_rounds_question_id", "room_rounds", ["question_id"])
    op.execute("""
        CREATE TABLE answers (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            round_id uuid NOT NULL REFERENCES room_rounds(id) ON DELETE CASCADE,
            room_id uuid NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
            user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            selected_option_ids uuid[],
            text_answer text,
            is_correct boolean NOT NULL,
            partial_ratio numeric(4,3),
            score integer NOT NULL,
            response_time_ms integer NOT NULL,
            answered_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (round_id, user_id)
        )
    """)
    op.create_index("ix_answers_room_id", "answers", ["room_id"])


def downgrade() -> None:
    op.drop_table("answers")
    op.drop_table("room_rounds")
    op.drop_index("ix_rooms_next_action_at", table_name="rooms")
    op.drop_column("rooms", "next_action_at")
