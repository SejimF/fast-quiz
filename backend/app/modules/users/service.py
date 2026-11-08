from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cache_keys
from app.core.cache import Cache
from app.core.db import get_session
from app.core.errors import validation_error
from app.modules.users.repository import UsersRepository
from app.modules.users.schemas import UserCredentials, UserPublic

_UNIQUE_CONSTRAINTS = {"users_email_key": "email", "users_username_key": "username"}
PROFILE_TTL_S = 30 * 60


class _UserNotFound(Exception):
    pass


class UsersService:
    def __init__(self, session: AsyncSession, cache: Cache) -> None:
        self._session = session
        self._repo = UsersRepository(session)
        self._cache = cache

    async def create(
        self, *, email: str, username: str, display_name: str, password_hash: str
    ) -> UserPublic:
        """Create a user inside the caller's transaction; taken fields give VALIDATION_ERROR."""
        taken = await self._repo.taken_fields(email, username)
        if taken:
            raise validation_error(dict.fromkeys(sorted(taken), "taken"))
        try:
            # A savepoint keeps the outer transaction usable if a concurrent insert wins.
            async with self._session.begin_nested():
                user = await self._repo.add(
                    email=email,
                    username=username,
                    display_name=display_name,
                    password_hash=password_hash,
                )
        except IntegrityError as exc:
            constraint = getattr(getattr(exc.orig, "__cause__", None), "constraint_name", None)
            field = _UNIQUE_CONSTRAINTS.get(str(constraint))
            if field is None:
                raise
            raise validation_error({field: "taken"}) from exc
        return UserPublic.model_validate(user)

    async def credentials_for_login(self, login: str) -> UserCredentials | None:
        user = await self._repo.find_by_login(login)
        return UserCredentials.model_validate(user) if user else None

    async def get_profile(self, user_id: UUID) -> UserPublic | None:
        """Cached profile (cache-aside, docs/cache.md). Missing users are not cached."""
        try:
            return await self._cache.get_or_load(
                cache_keys.user_profile(user_id),
                PROFILE_TTL_S,
                lambda: self._load_profile(user_id),
                UserPublic,
            )
        except _UserNotFound:
            return None

    async def _load_profile(self, user_id: UUID) -> UserPublic:
        user = await self._repo.get(user_id)
        if user is None:
            raise _UserNotFound
        return UserPublic.model_validate(user)


def get_users_service(
    request: Request, session: Annotated[AsyncSession, Depends(get_session)]
) -> UsersService:
    return UsersService(session, request.app.state.cache)
