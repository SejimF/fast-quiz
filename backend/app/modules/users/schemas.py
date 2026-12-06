from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class UserPublic(BaseModel):
    """Profile as shown to the user. Never contains the password or its hash."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    username: str
    display_name: str
    created_at: datetime


class UserCredentials(BaseModel):
    """Internal: used by the auth service to verify a password. Never returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    password_hash: str


class UserSearchResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    display_name: str
