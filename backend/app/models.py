"""Imports every ORM model so that the metadata is complete (Alembic autogenerate)."""

from app.core.db import Base
from app.modules.auth.models import RefreshToken
from app.modules.users.models import User

metadata = Base.metadata

__all__ = ["RefreshToken", "User", "metadata"]
