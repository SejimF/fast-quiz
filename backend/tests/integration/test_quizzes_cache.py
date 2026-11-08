"""Cache of quizzes: quiz:{id} and user:{uid}:quizzes (TASK-004, AC7; docs/cache.md)."""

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
from tests.integration.questions_helpers import QUESTIONS, auth_for, create, single
from tests.integration.quizzes_helpers import QUIZZES, create_quiz, put_order, quiz_url


@pytest.fixture
async def alice(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "alice")


@pytest.fixture
async def questions(client: AsyncClient, alice: dict[str, str]) -> list[str]:
    return [(await create(client, alice, single(text=f"Вопрос {n}")))["id"] for n in range(2)]


@pytest.fixture
async def quiz(client: AsyncClient, alice: dict[str, str], questions: list[str]) -> dict[str, Any]:
    quiz = await create_quiz(client, alice)
    response = await put_order(client, alice, quiz, questions)
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


async def _reads(client: AsyncClient, auth: dict[str, str], quiz: dict[str, Any]) -> list[Any]:
    bodies = []
    for url in (quiz_url(quiz), QUIZZES):
        response = await client.get(url, headers=auth)
        assert response.status_code == 200, (url, response.text)
        bodies.append(response.json())
    return bodies


async def test_second_reads_do_not_query_the_database(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any], queries: QueryCounter
) -> None:
    first = await _reads(client, alice, quiz)

    before = queries.count
    second = await _reads(client, alice, quiz)

    assert queries.count == before
    assert second == first


async def test_quiz_key_holds_ids_not_question_data(
    app: FastAPI, client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any]
) -> None:
    await _reads(client, alice, quiz)
    redis: Redis = app.state.redis

    raw = await redis.get(cache_keys.quiz(quiz["id"]))

    assert raw is not None
    assert b"question_ids" in raw
    assert "Вопрос".encode() not in raw


async def test_patch_quiz_is_visible(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any]
) -> None:
    await _reads(client, alice, quiz)

    await client.patch(quiz_url(quiz), json={"title": "Новое"}, headers=alice)

    detail, cards = await _reads(client, alice, quiz)
    assert detail["title"] == "Новое"
    assert cards[0]["title"] == "Новое"


async def test_put_order_is_visible(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any], questions: list[str]
) -> None:
    await _reads(client, alice, quiz)

    await put_order(client, alice, quiz, questions[::-1][:1])

    detail, cards = await _reads(client, alice, quiz)
    assert [q["id"] for q in detail["questions"]] == questions[::-1][:1]
    assert cards[0]["question_count"] == 1


async def test_create_and_delete_reset_list(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any]
) -> None:
    await _reads(client, alice, quiz)

    second = await create_quiz(client, alice, title="Второй")
    assert len((await client.get(QUIZZES, headers=alice)).json()) == 2

    await client.delete(quiz_url(second), headers=alice)
    assert len((await client.get(QUIZZES, headers=alice)).json()) == 1
    assert (await client.get(quiz_url(second), headers=alice)).status_code == 404


async def test_question_change_is_visible_in_quiz(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any], questions: list[str]
) -> None:
    await _reads(client, alice, quiz)

    await client.patch(f"{QUESTIONS}/{questions[0]}", json={"text": "Изменён"}, headers=alice)

    detail = (await client.get(quiz_url(quiz), headers=alice)).json()
    assert detail["questions"][0]["text"] == "Изменён"


async def test_rejected_put_keeps_cache(
    app: FastAPI, client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any]
) -> None:
    await _reads(client, alice, quiz)
    redis: Redis = app.state.redis
    keys = [cache_keys.quiz(quiz["id"]), cache_keys.user_quizzes(quiz["author_id"])]
    before = [await redis.get(key) for key in keys]

    ids = [q["id"] for q in quiz["questions"]]
    response = await put_order(client, alice, quiz, [ids[0], ids[0]])

    assert response.status_code == 422
    assert [await redis.get(key) for key in keys] == before


async def test_flushall_gives_identical_answers(
    app: FastAPI, client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any]
) -> None:
    before = await _reads(client, alice, quiz)
    await app.state.redis.flushdb()

    assert await _reads(client, alice, quiz) == before


async def test_reads_work_without_redis(
    app: FastAPI,
    settings: Settings,
    client: AsyncClient,
    alice: dict[str, str],
    quiz: dict[str, Any],
) -> None:
    expected = await _reads(client, alice, quiz)
    failing = FailingRedis.from_url(settings.redis_url)
    app.state.redis, app.state.cache = failing, Cache(failing)

    assert await _reads(client, alice, quiz) == expected
