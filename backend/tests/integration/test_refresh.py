import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta

import pytest
from httpx import AsyncClient, Response
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.core.cache import Cache
from app.core.config import Settings
from app.core.errors import AppError
from app.modules.auth.schemas import RegisterRequest
from app.modules.auth.service import AuthService
from app.modules.users.service import UsersService
from tests.clock import FrozenClock
from tests.integration.auth_helpers import (
    LOGOUT_URL,
    REFRESH_COOKIE,
    REFRESH_URL,
    refresh_cookie_header,
    refresh_token_of,
    register,
    registration,
)


async def _refresh_with(client: AsyncClient, token: str) -> Response:
    """Send exactly this refresh token, ignoring whatever the cookie jar holds."""
    client.cookies.clear()
    return await client.post(REFRESH_URL, headers={"Cookie": f"{REFRESH_COOKIE}={token}"})


def _assert_unauthorized(response: Response) -> None:
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


async def test_refresh_issues_new_pair(client: AsyncClient) -> None:
    registered = await register(client)
    old_token = refresh_token_of(registered)

    response = await _refresh_with(client, old_token)

    assert response.status_code == 200
    body = response.json()
    assert body["user"] == registered.json()["user"]
    assert body["access_token"]
    new_token = refresh_token_of(response)
    assert new_token != old_token
    assert "httponly" in refresh_cookie_header(response).lower()


async def test_reusing_rotated_token_is_unauthorized(client: AsyncClient) -> None:
    old_token = refresh_token_of(await register(client))
    first = await _refresh_with(client, old_token)
    assert first.status_code == 200

    _assert_unauthorized(await _refresh_with(client, old_token))


async def test_new_token_works_after_rotation(client: AsyncClient) -> None:
    old_token = refresh_token_of(await register(client))
    new_token = refresh_token_of(await _refresh_with(client, old_token))

    assert (await _refresh_with(client, new_token)).status_code == 200


async def test_expired_refresh_token_is_unauthorized(
    client: AsyncClient, clock: FrozenClock
) -> None:
    token = refresh_token_of(await register(client))

    clock.advance(timedelta(days=30, seconds=1))

    _assert_unauthorized(await _refresh_with(client, token))


@pytest.mark.parametrize("token", [None, "", "garbage"])
async def test_missing_or_unknown_token_is_unauthorized(
    client: AsyncClient, token: str | None
) -> None:
    client.cookies.clear()
    if token is None:
        response = await client.post(REFRESH_URL)
    else:
        response = await _refresh_with(client, token)

    _assert_unauthorized(response)


async def test_logout_revokes_refresh_token_and_clears_cookie(client: AsyncClient) -> None:
    token = refresh_token_of(await register(client))
    client.cookies.clear()

    response = await client.post(LOGOUT_URL, headers={"Cookie": f"{REFRESH_COOKIE}={token}"})

    assert response.status_code == 204
    cookie = refresh_cookie_header(response).lower()
    assert "max-age=0" in cookie
    assert "path=/api/v1/auth" in cookie
    _assert_unauthorized(await _refresh_with(client, token))


async def test_logout_without_cookie_is_noop(client: AsyncClient) -> None:
    client.cookies.clear()

    response = await client.post(LOGOUT_URL)

    assert response.status_code == 204


# --- race: two concurrent refreshes with one token, real commits in separate sessions ---


@pytest.fixture
async def committed_user_token(
    engine: AsyncEngine, settings: Settings, clock: FrozenClock
) -> AsyncIterator[str]:
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    cache = Cache(Redis.from_url(settings.redis_url))
    async with sessions() as session:
        service = AuthService(session, UsersService(session, cache), settings, clock)
        issued = await service.register(
            RegisterRequest(**registration(email="race@example.com", username="race"))
        )
    yield issued.refresh_token
    async with sessions() as session:
        await session.execute(text("DELETE FROM users WHERE username = 'race'"))
        await session.commit()


async def test_concurrent_refresh_with_same_token_succeeds_once(
    engine: AsyncEngine, settings: Settings, clock: FrozenClock, committed_user_token: str
) -> None:
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def attempt() -> str:
        async with sessions() as session:
            service = AuthService(
                session,
                UsersService(session, Cache(Redis.from_url(settings.redis_url))),
                settings,
                clock,
            )
            try:
                await service.refresh(committed_user_token)
            except AppError as exc:
                return exc.code
            return "ok"

    results = await asyncio.gather(*(attempt() for _ in range(5)))

    assert sorted(results) == ["UNAUTHORIZED"] * 4 + ["ok"]
