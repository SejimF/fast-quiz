"""Imports every ORM model so that the metadata is complete (Alembic autogenerate)."""

from app.core.db import Base
from app.modules.auth.models import RefreshToken
from app.modules.catalog.models import Category, Tag
from app.modules.game.models import Answer, RoomRound
from app.modules.questions.models import Question, QuestionOption, QuestionTag, QuestionTextAnswer
from app.modules.quizzes.models import Quiz, QuizQuestion
from app.modules.rooms.models import Room, RoomInvite, RoomPlayer
from app.modules.users.models import User

metadata = Base.metadata

__all__ = [
    "Answer",
    "Category",
    "Question",
    "QuestionOption",
    "QuestionTag",
    "QuestionTextAnswer",
    "Quiz",
    "QuizQuestion",
    "RefreshToken",
    "Room",
    "RoomInvite",
    "RoomPlayer",
    "RoomRound",
    "Tag",
    "User",
    "metadata",
]
