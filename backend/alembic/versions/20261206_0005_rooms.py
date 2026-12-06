"""Add rooms, invites and players."""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE TYPE room_status AS ENUM ('lobby', 'countdown', 'in_progress', 'finished', 'cancelled')")
    op.execute("CREATE TYPE invite_status AS ENUM ('pending', 'accepted', 'declined')")
    op.execute("""
        CREATE TABLE rooms (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            quiz_id uuid NOT NULL REFERENCES quizzes(id),
            host_id uuid NOT NULL REFERENCES users(id),
            code text NOT NULL UNIQUE,
            status room_status NOT NULL DEFAULT 'lobby',
            current_round_index integer,
            settings jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            last_activity_at timestamptz NOT NULL,
            started_at timestamptz,
            finished_at timestamptz,
            countdown_starts_at timestamptz,
            event_seq integer NOT NULL DEFAULT 0
        )
    """)
    op.execute("""
        CREATE TABLE room_invites (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            room_id uuid NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
            user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            invited_by uuid NOT NULL REFERENCES users(id),
            status invite_status NOT NULL DEFAULT 'pending',
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (room_id, user_id)
        )
    """)
    op.create_index("ix_room_invites_user_status", "room_invites", ["user_id", "status"])
    op.execute("""
        CREATE TABLE room_players (
            room_id uuid REFERENCES rooms(id) ON DELETE CASCADE,
            user_id uuid REFERENCES users(id) ON DELETE CASCADE,
            is_ready boolean NOT NULL DEFAULT false,
            kicked boolean NOT NULL DEFAULT false,
            joined_at timestamptz NOT NULL DEFAULT now(),
            left_at timestamptz,
            final_score integer,
            final_rank integer,
            PRIMARY KEY (room_id, user_id)
        )
    """)
    op.create_index("ix_room_players_user_id", "room_players", ["user_id"])


def downgrade() -> None:
    op.drop_table("room_players")
    op.drop_table("room_invites")
    op.drop_table("rooms")
    op.execute("DROP TYPE invite_status")
    op.execute("DROP TYPE room_status")
