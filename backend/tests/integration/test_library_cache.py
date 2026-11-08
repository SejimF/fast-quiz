"""Library cache: id pages under lib:ver, public cards without answers (TASK-005, AC8)."""

import json
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from redis.asyncio import Redis

from app.core import cache_keys
from app.core.cache import Cache
from app.core.config import Settings
from tests.fakes import FailingRedis
from tests.integration.library_helpers import (
    LIBRARY,
    SECRET_KEYS,
    create_public,
    keys_of,
    publish,
    unpublish,
)
from tests.integration.query_counter import QueryCounter
from tests.integration.questions_helpers import QUESTIONS, auth_for, create, multiple, single


@pytest.fixture
async def alice(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "alice")


@pytest.fixture
async def question(client: AsyncClient, alice: dict[str, str]) -> dict[str, Any]:
    return await create_public(client, alice, multiple())


async def _library(client: AsyncClient) -> Any:
    response = await client.get(LIBRARY, params={"tags": ["sql"]})
    assert response.status_code == 200, response.text
    return response.json()


async def _texts(client: AsyncClient) -> list[str]:
    return [item["text"] for item in (await _library(client))["items"]]


async def test_second_read_does_not_query_the_database(
    client: AsyncClient, question: dict[str, Any], queries: QueryCounter
) -> None:
    first = await _library(client)

    before = queries.count
    second = await _library(client)

    assert queries.count == before
    assert second == first


async def test_publish_resets_pages(client: AsyncClient, alice: dict[str, str]) -> None:
    draft = await create(client, alice, multiple(text="Новый"))
    assert await _texts(client) == []

    await publish(client, alice, draft["id"])

    assert await _texts(client) == ["Новый"]


async def test_unpublish_resets_pages(
    client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    assert len(await _texts(client)) == 1

    await unpublish(client, alice, question["id"])

    assert await _texts(client) == []


async def test_edit_of_public_question_resets_pages_and_card(
    client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    await _library(client)

    await client.patch(f"{QUESTIONS}/{question['id']}", json={"text": "Правка"}, headers=alice)
    assert await _texts(client) == ["Правка"]

    await client.patch(f"{QUESTIONS}/{question['id']}", json={"tags": ["db"]}, headers=alice)
    assert await _texts(client) == []


async def test_delete_of_public_question_resets_pages(
    client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    await _library(client)

    await client.delete(f"{QUESTIONS}/{question['id']}", headers=alice)

    assert await _texts(client) == []


async def test_private_edit_keeps_library_version(
    app: FastAPI, client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    draft = await create(client, alice, single())
    redis: Redis = app.state.redis
    version = await redis.get(cache_keys.library_version())

    await client.patch(f"{QUESTIONS}/{draft['id']}", json={"text": "Правка"}, headers=alice)

    assert await redis.get(cache_keys.library_version()) == version


async def test_rejected_publish_keeps_cache(
    app: FastAPI, client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    await _library(client)
    redis: Redis = app.state.redis
    version = await redis.get(cache_keys.library_version())
    no_category = await create(client, alice, single())

    assert (await publish(client, alice, no_category["id"])).status_code == 422

    assert await redis.get(cache_keys.library_version()) == version


async def test_redis_holds_ids_and_public_cards_only(
    app: FastAPI, client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    await create_public(client, alice, single(text="Второй", category={"id": None, "name": "X"}))
    await client.get(LIBRARY)
    await _library(client)
    redis: Redis = app.state.redis

    public_keys = [key.decode() for key in await redis.keys("q:*:public")]
    page_keys = [key.decode() for key in await redis.keys("lib:v*:*")]

    assert len(public_keys) == 2
    for key in public_keys:
        value = json.loads(await redis.get(key))
        assert value["text"]
        assert keys_of(value) & SECRET_KEYS == set(), key
    assert len(page_keys) == 2
    for key in page_keys:
        assert set(json.loads(await redis.get(key))) == {"ids", "next_cursor"}


async def test_flushall_gives_identical_answers(
    app: FastAPI, client: AsyncClient, question: dict[str, Any]
) -> None:
    before = await _library(client)
    redis: Redis = app.state.redis
    await redis.flushdb()

    assert await _library(client) == before


async def test_library_works_without_redis(
    app: FastAPI, settings: Settings, client: AsyncClient, question: dict[str, Any]
) -> None:
    expected = await _library(client)
    failing = FailingRedis.from_url(settings.redis_url)
    app.state.redis, app.state.cache = failing, Cache(failing)

    assert await _library(client) == expected
