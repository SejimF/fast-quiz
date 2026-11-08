"""CRUD of quizzes and author rights (TASK-004, AC3, AC4)."""

from typing import Any

import pytest
from httpx import AsyncClient

from tests.integration.questions_helpers import auth_for, create, single
from tests.integration.quizzes_helpers import QUIZZES, create_quiz, put_order, quiz_url


@pytest.fixture
async def alice(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "alice")


@pytest.fixture
async def bob(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "bob")


async def test_create_uses_defaults(client: AsyncClient, alice: dict[str, str]) -> None:
    quiz = await create_quiz(client, alice, title="  История  ")

    assert quiz["title"] == "История"
    assert quiz["description"] is None
    assert quiz["default_time_limit_sec"] == 30
    assert quiz["shuffle_questions"] is False
    assert quiz["shuffle_options"] is True
    assert quiz["questions"] == []


@pytest.mark.parametrize("value", [5, 300])
async def test_time_limit_bounds_accepted(
    client: AsyncClient, alice: dict[str, str], value: int
) -> None:
    quiz = await create_quiz(client, alice, default_time_limit_sec=value)

    assert quiz["default_time_limit_sec"] == value


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "T", "default_time_limit_sec": 4},
        {"title": "T", "default_time_limit_sec": 301},
        {"title": "   "},
        {"title": "x" * 201},
        {"title": "T", "description": "x" * 2001},
    ],
)
async def test_invalid_quiz_rejected(
    client: AsyncClient, alice: dict[str, str], payload: dict[str, Any]
) -> None:
    response = await client.post(QUIZZES, json=payload, headers=alice)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_list_returns_only_own_quizzes(
    client: AsyncClient, alice: dict[str, str], bob: dict[str, str]
) -> None:
    mine = await create_quiz(client, alice, title="Мой")
    await create_quiz(client, bob, title="Чужой")

    response = await client.get(QUIZZES, headers=alice)

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": mine["id"],
            "title": "Мой",
            "description": None,
            "question_count": 0,
            "updated_at": mine["updated_at"],
        }
    ]


async def test_get_empty_quiz(client: AsyncClient, alice: dict[str, str]) -> None:
    quiz = await create_quiz(client, alice)

    response = await client.get(quiz_url(quiz), headers=alice)

    assert response.status_code == 200
    assert response.json() == quiz


async def test_patch_changes_only_given_fields(client: AsyncClient, alice: dict[str, str]) -> None:
    quiz = await create_quiz(client, alice, description="Описание")

    response = await client.patch(
        quiz_url(quiz), json={"default_time_limit_sec": 60, "shuffle_options": False}, headers=alice
    )

    assert response.status_code == 200
    body = response.json()
    assert body["default_time_limit_sec"] == 60
    assert body["shuffle_options"] is False
    assert body["title"] == "Тест"
    assert body["description"] == "Описание"
    assert body["updated_at"] >= quiz["updated_at"]


async def test_patch_can_clear_description(client: AsyncClient, alice: dict[str, str]) -> None:
    quiz = await create_quiz(client, alice, description="Описание")

    response = await client.patch(quiz_url(quiz), json={"description": None}, headers=alice)

    assert response.json()["description"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {"title": None},
        {"default_time_limit_sec": None},
        {"shuffle_questions": None},
        {"default_time_limit_sec": 301},
    ],
)
async def test_patch_rejects_invalid(
    client: AsyncClient, alice: dict[str, str], payload: dict[str, Any]
) -> None:
    quiz = await create_quiz(client, alice)

    response = await client.patch(quiz_url(quiz), json=payload, headers=alice)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_delete_quiz(client: AsyncClient, alice: dict[str, str]) -> None:
    quiz = await create_quiz(client, alice)

    response = await client.delete(quiz_url(quiz), headers=alice)

    assert response.status_code == 204
    assert (await client.get(quiz_url(quiz), headers=alice)).status_code == 404
    assert (await client.delete(quiz_url(quiz), headers=alice)).status_code == 404


async def test_foreign_quiz_is_not_found(
    client: AsyncClient, alice: dict[str, str], bob: dict[str, str]
) -> None:
    question = await create(client, alice, single())
    quiz = await create_quiz(client, alice)
    quiz = (await put_order(client, alice, quiz, [question["id"]])).json()

    responses = [
        await client.get(quiz_url(quiz), headers=bob),
        await client.patch(quiz_url(quiz), json={"title": "Взлом"}, headers=bob),
        await client.delete(quiz_url(quiz), headers=bob),
        await put_order(client, bob, quiz, []),
    ]

    assert [r.status_code for r in responses] == [404, 404, 404, 404]
    assert {r.json()["error"]["code"] for r in responses} == {"NOT_FOUND"}
    assert (await client.get(quiz_url(quiz), headers=alice)).json() == quiz


async def test_requires_auth(client: AsyncClient) -> None:
    response = await client.get(QUIZZES)

    assert response.status_code == 401
