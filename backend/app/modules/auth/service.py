from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import db
from app.core.clock import Clock, get_clock
from app.core.config import Settings
from app.core.db import get_session
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)
from app.modules.auth.repository import RefreshTokensRepository
from app.modules.auth.schemas import AuthResponse, IssuedSession, LoginRequest, RegisterRequest
from app.modules.users.schemas import UserPublic
from app.modules.users.service import UsersService, get_users_service

_DUMMY_HASH = hash_password("timing-equaliser-not-a-real-password")


def _invalid_credentials() -> AppError:
    return AppError("UNAUTHORIZED", "Invalid credentials", status_code=401)


def _invalid_session() -> AppError:
    return AppError("UNAUTHORIZED", "Session expired or revoked", status_code=401)


class AuthService:
    def __init__(
        self, session: AsyncSession, users: UsersService, settings: Settings, clock: Clock
    ) -> None:
        self._session = session
        self._users = users
        self._settings = settings
        self._clock = clock
        self._tokens = RefreshTokensRepository(session)

    @property
    def access_ttl(self) -> timedelta:
        return timedelta(minutes=self._settings.access_token_ttl_min)

    @property
    def refresh_ttl(self) -> timedelta:
        return timedelta(days=self._settings.refresh_token_ttl_days)

    async def register(self, request: RegisterRequest) -> IssuedSession:
        user = await self._users.create(
            email=request.email,
            username=request.username,
            display_name=request.display_name,
            password_hash=hash_password(request.password),
        )
        issued = await self._issue(user)
        await db.commit(self._session)
        return issued

    async def login(self, request: LoginRequest) -> IssuedSession:
        credentials = await self._users.credentials_for_login(request.login)
        # Verify against a dummy hash for unknown logins to keep timing uniform.
        password_hash = credentials.password_hash if credentials else _DUMMY_HASH
        if not verify_password(request.password, password_hash) or credentials is None:
            raise _invalid_credentials()
        user = await self._users.get_profile(credentials.id)
        if user is None:
            raise _invalid_credentials()
        issued = await self._issue(user)
        await db.commit(self._session)
        return issued

    async def refresh(self, refresh_token: str | None) -> IssuedSession:
        """Rotate: revoke the presented token and issue a new pair in one transaction."""
        if not refresh_token:
            raise _invalid_session()
        user_id = await self._tokens.revoke_active(
            hash_refresh_token(refresh_token), self._clock.now()
        )
        user = await self._users.get_profile(user_id) if user_id else None
        if user is None:
            await self._session.rollback()
            raise _invalid_session()
        issued = await self._issue(user)
        await db.commit(self._session)
        return issued

    async def logout(self, refresh_token: str | None) -> None:
        if not refresh_token:
            return
        await self._tokens.revoke_active(hash_refresh_token(refresh_token), self._clock.now())
        await db.commit(self._session)

    async def _issue(self, user: UserPublic) -> IssuedSession:
        now = self._clock.now()
        refresh_token = new_refresh_token()
        await self._tokens.add(
            user_id=user.id,
            token_hash=hash_refresh_token(refresh_token),
            expires_at=now + self.refresh_ttl,
        )
        access_token = create_access_token(
            user.id, secret=self._settings.jwt_secret, ttl=self.access_ttl, now=now
        )
        response = AuthResponse(
            user=user,
            access_token=access_token,
            expires_in=int(self.access_ttl.total_seconds()),
        )
        return IssuedSession(response=response, refresh_token=refresh_token)


def get_auth_service(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    users: Annotated[UsersService, Depends(get_users_service)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> AuthService:
    return AuthService(session, users, request.app.state.settings, clock)
