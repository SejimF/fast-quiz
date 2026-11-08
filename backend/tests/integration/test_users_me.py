import json
from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core import cache_keys
from app.core.security import hash_refresh_token
from tests.clock import FrozenClock
from tests.integration.auth_helpers import ME_URL, bearer, refresh_token_of, register


class QueryCounter:
    def __init__(self) -> None:
        self.count = 0

    def __call__(self, *_: Any) -> None:
        self.count += 1


@pytest.fixture
def queries(engine: AsyncEngine) -> Iterator[QueryCounter]:
    counter = QueryCounter()
    event.listen(engine.sync_engine, "before_cursor_execute", counter)
    yield counter
    event.remove(engine.sync_engine, "before_cursor_execute", counter)


def _assert_unauthorized(status_code: int, body: dict[str, Any]) -> None:
    assert status_code == 401
    assert body["error"]["code"] == "UNAUTHORIZED"


async def test_me_returns_profile(client: AsyncClient) -> None:
    registered = (await register(client)).json()

    response = await client.get(ME_URL, headers=bearer(registered["access_token"]))

    assert response.status_code == 200
    assert response.json() == registered["user"]


async def test_me_without_token_is_unauthorized(client: AsyncClient) -> None:
    response = await client.get(ME_URL)

    _assert_unauthorized(response.status_code, response.json())


@pytest.mark.parametrize("header", ["Bearer garbage", "Bearer ", "Basic dXNlcjpwYXNz", "garbage"])
async def test_me_with_bad_token_is_unauthorized(client: AsyncClient, header: str) -> None:
    response = await client.get(ME_URL, headers={"Authorization": header})

    _assert_unauthorized(response.status_code, response.json())


async def test_me_with_expired_token_is_unauthorized(
    client: AsyncClient, clock: FrozenClock
) -> None:
    access_token = (await register(client)).json()["access_token"]

    clock.advance(timedelta(minutes=15, seconds=1))
    response = await client.get(ME_URL, headers=bearer(access_token))

    _assert_unauthorized(response.status_code, response.json())


async def test_me_is_served_from_cache_on_second_read(
    client: AsyncClient, queries: QueryCounter
) -> None:
    access_token = (await register(client)).json()["access_token"]
    await client.get(ME_URL, headers=bearer(access_token))

    before = queries.count
    response = await client.get(ME_URL, headers=bearer(access_token))

    assert response.status_code == 200
    assert queries.count == before


async def test_profile_cache_holds_only_public_profile(app: FastAPI, client: AsyncClient) -> None:
    registered = await register(client)
    body = registered.json()
    await client.get(ME_URL, headers=bearer(body["access_token"]))
    redis: Redis = app.state.redis

    cached = await redis.get(cache_keys.user_profile(body["user"]["id"]))

    assert cached is not None
    assert json.loads(cached) == body["user"]
    refresh_token = refresh_token_of(registered)
    for key in await redis.keys("*"):
        value = await redis.get(key) or b""
        for secret in (refresh_token, hash_refresh_token(refresh_token), "password", "argon2"):
            assert secret.encode() not in key
            assert secret.encode() not in value
