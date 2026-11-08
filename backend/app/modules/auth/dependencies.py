from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.clock import Clock, get_clock
from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import InvalidTokenError, decode_access_token
from app.modules.users.schemas import UserPublic
from app.modules.users.service import UsersService, get_users_service

_bearer = HTTPBearer(auto_error=False)


def _unauthorized() -> AppError:
    return AppError("UNAUTHORIZED", "Authentication required", status_code=401)


async def current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    users: Annotated[UsersService, Depends(get_users_service)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> UserPublic:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()
    settings: Settings = request.app.state.settings
    try:
        user_id = decode_access_token(
            credentials.credentials, secret=settings.jwt_secret, now=clock.now()
        )
    except InvalidTokenError as exc:
        raise _unauthorized() from exc
    user = await users.get_profile(user_id)
    if user is None:
        raise _unauthorized()
    return user


CurrentUser = Annotated[UserPublic, Depends(current_user)]
