import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.core.cache import Cache
from app.core.config import Settings
from tests.fakes import FailingRedis
from tests.integration.auth_helpers import (
    LOGIN_URL,
    ME_URL,
    PASSWORD,
    REGISTER_URL,
    bearer,
    register,
    registration,
)


@pytest.fixture
def redis_down(app: FastAPI, settings: Settings) -> None:
    failing = FailingRedis.from_url(settings.redis_url)
    app.state.redis = failing
    app.state.cache = Cache(failing)


def _assert_unavailable(status_code: int, body: dict[str, dict[str, str]]) -> None:
    assert status_code == 503
    assert body["error"]["code"] == "SERVICE_UNAVAILABLE"


@pytest.mark.usefixtures("redis_down")
async def test_register_fails_closed_without_redis(client: AsyncClient) -> None:
    response = await client.post(REGISTER_URL, json=registration())

    _assert_unavailable(response.status_code, response.json())


async def test_login_fails_closed_without_redis(
    app: FastAPI, settings: Settings, client: AsyncClient
) -> None:
    await register(client)
    failing = FailingRedis.from_url(settings.redis_url)
    app.state.redis, app.state.cache = failing, Cache(failing)

    response = await client.post(LOGIN_URL, json={"login": "alice", "password": PASSWORD})

    _assert_unavailable(response.status_code, response.json())


async def test_me_still_works_without_redis(
    app: FastAPI, settings: Settings, client: AsyncClient
) -> None:
    registered = (await register(client)).json()
    failing = FailingRedis.from_url(settings.redis_url)
    app.state.redis, app.state.cache = failing, Cache(failing)

    response = await client.get(ME_URL, headers=bearer(registered["access_token"]))

    assert response.status_code == 200
    assert response.json() == registered["user"]
