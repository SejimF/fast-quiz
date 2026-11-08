from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, EmailStr, Field, StringConstraints

from app.modules.users.schemas import UserPublic


def _lower(value: object) -> object:
    return value.lower() if isinstance(value, str) else value


# Lowercased before the pattern check (decisions.md): "Alice" is stored as "alice".
Username = Annotated[str, BeforeValidator(_lower), StringConstraints(pattern=r"^[a-z0-9_]{3,32}$")]
Password = Annotated[str, Field(min_length=8)]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class RegisterRequest(BaseModel):
    email: EmailStr
    username: Username
    password: Password
    display_name: DisplayName


class LoginRequest(BaseModel):
    login: Annotated[str, Field(min_length=1, description="Email or username")]
    password: Annotated[str, Field(min_length=1)]


class AuthResponse(BaseModel):
    """Access token in the body; the refresh token travels only in an httpOnly cookie."""

    user: UserPublic
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


@dataclass(frozen=True)
class IssuedSession:
    response: AuthResponse
    refresh_token: str
