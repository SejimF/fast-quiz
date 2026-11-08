"""Cache behaviour of questions and catalog (docs/cache.md, section "Тесты")."""

from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from redis.asyncio import Redis

from app.core import cache_keys
from app.core.cache import Cache
from app.core.config import Settings
from tests.fakes import FailingRedis
from tests.integration.query_counter import QueryCounter
from tests.integration.questions_helpers import (
    MINE,
    QUESTIONS,
    auth_for,
    create,
    multiple,
    single,
)

CATEGORIES = "/api/v1/categories"
TAGS = "/api/v1/tags"


@pytest.fixture
async def alice(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "alice")


@pytest.fixture
async def question(client: AsyncClient, alice: dict[str, str]) -> dict[str, Any]:
    return await create(client, alice, multiple())


def _url(question: dict[str, Any]) -> str:
    return f"{QUESTIONS}/{question['id']}"


async def _reads(client: AsyncClient, auth: dict[str, str], question: dict[str, Any]) -> list[Any]:
    """Every cached read of this stage, as JSON bodies."""
    urls: list[tuple[str, dict[str, str]]] = [
        (_url(question), {}),
        (MINE, {}),
        (MINE, {"tag": "sql", "q": "СУБД"}),
        (CATEGORIES, {}),
        (CATEGORIES, {"q": "баз"}),
        (TAGS, {"q": "sq"}),
    ]
    bodies = []
    for url, params in urls:
        response = await client.get(url, params=params, headers=auth)
        assert response.status_code == 200, (url, response.text)
        bodies.append(response.json())
    return bodies


# 1. The second read does not touch the database.


async def test_second_reads_do_not_query_the_database(
    client: AsyncClient, alice: dict[str, str], question: dict[str, Any], queries: QueryCounter
) -> None:
    first = await _reads(client, alice, question)

    before = queries.count
    second = await _reads(client, alice, question)

    assert queries.count == before
    assert second == first


# 2. After a change the next read returns new data.


async def test_patch_is_visible_in_question_and_lists(
    client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    await _reads(client, alice, question)

    await client.patch(_url(question), json={"text": "Обновлённый текст"}, headers=alice)

    assert (await client.get(_url(question), headers=alice)).json()["text"] == "Обновлённый текст"
    mine = (await client.get(MINE, headers=alice)).json()
    assert mine["items"][0]["text"] == "Обновлённый текст"


async def test_create_and_delete_reset_my_list(
    client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    assert (await client.get(MINE, headers=alice)).json()["total"] == 1

    second = await create(client, alice, single())
    assert (await client.get(MINE, headers=alice)).json()["total"] == 2

    await client.delete(_url(second), headers=alice)
    mine = (await client.get(MINE, headers=alice)).json()
    assert mine["total"] == 1
    assert (await client.get(_url(second), headers=alice)).status_code == 404


async def test_new_category_resets_list_and_autocomplete(
    client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    await _reads(client, alice, question)

    await client.post(CATEGORIES, json={"name": "Базовая математика"}, headers=alice)

    names = [c["name"] for c in (await client.get(CATEGORIES, headers=alice)).json()]
    assert "Базовая математика" in names
    found = (await client.get(CATEGORIES, params={"q": "баз"}, headers=alice)).json()
    assert [c["name"] for c in found] == ["Базовая математика", "Базы данных"]


# 3. A rolled back write leaves the cache untouched.


async def test_rejected_patch_keeps_cache(
    app: FastAPI, client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    await _reads(client, alice, question)
    redis: Redis = app.state.redis
    key = cache_keys.question_full(question["id"])
    cached_before = await redis.get(key)
    version_key = cache_keys.user_questions_version(question["author_id"])
    version_before = await redis.get(version_key)

    response = await client.patch(_url(question), json={"type": "single"}, headers=alice)

    assert response.status_code == 422
    assert await redis.get(key) == cached_before
    assert await redis.get(version_key) == version_before


# 4. Public keys contain no correctness fields: there are no public keys before TASK-005.
#    The author key keeps answers, which is expected; it must never be used for public data.


async def test_only_private_question_key_holds_answers(
    app: FastAPI, client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    await _reads(client, alice, question)
    redis: Redis = app.state.redis

    keys = {key.decode() for key in await redis.keys("q:*")}

    assert keys == {cache_keys.question_full(question["id"])}


# 5. After FLUSHALL the answers are identical.


async def test_flushall_gives_identical_answers(
    app: FastAPI, client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    before = await _reads(client, alice, question)
    redis: Redis = app.state.redis
    await redis.flushdb()

    assert await _reads(client, alice, question) == before


# 6. With Redis down reads still work.


async def test_reads_work_without_redis(
    app: FastAPI,
    settings: Settings,
    client: AsyncClient,
    alice: dict[str, str],
    question: dict[str, Any],
) -> None:
    expected = await _reads(client, alice, question)
    failing = FailingRedis.from_url(settings.redis_url)
    app.state.redis, app.state.cache = failing, Cache(failing)

    assert await _reads(client, alice, question) == expected
