"""PUT /quizzes/{id}/questions: full order of questions (TASK-004, AC1, AC2, AC5)."""

import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.integration.questions_helpers import QUESTIONS, auth_for, create, single
from tests.integration.quizzes_helpers import QUIZZES, create_quiz, put_order, quiz_url


@pytest.fixture
async def alice(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "alice")


@pytest.fixture
async def questions(client: AsyncClient, alice: dict[str, str]) -> list[str]:
    return [(await create(client, alice, single(text=f"Вопрос {n}")))["id"] for n in range(3)]


@pytest.fixture
async def quiz(client: AsyncClient, alice: dict[str, str]) -> dict[str, Any]:
    return await create_quiz(client, alice)


async def _order(client: AsyncClient, auth: dict[str, str], quiz: dict[str, Any]) -> list[str]:
    response = await client.get(quiz_url(quiz), headers=auth)
    assert response.status_code == 200, response.text
    return [q["id"] for q in response.json()["questions"]]


async def test_put_saves_order(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any], questions: list[str]
) -> None:
    a, b, c = questions

    response = await put_order(client, alice, quiz, [c, a, b])

    assert response.status_code == 200
    assert [q["id"] for q in response.json()["questions"]] == [c, a, b]
    assert response.json()["questions"][0]["text"] == "Вопрос 2"
    assert await _order(client, alice, quiz) == [c, a, b]


async def test_put_replaces_whole_list(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any], questions: list[str]
) -> None:
    a, b, c = questions
    await put_order(client, alice, quiz, [a, b, c])

    response = await put_order(client, alice, quiz, [c, b])

    assert response.status_code == 200
    assert await _order(client, alice, quiz) == [c, b]


async def test_empty_list_clears_quiz(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any], questions: list[str]
) -> None:
    await put_order(client, alice, quiz, questions)

    response = await put_order(client, alice, quiz, [])

    assert response.status_code == 200
    assert await _order(client, alice, quiz) == []


async def _assert_rejected(
    client: AsyncClient,
    auth: dict[str, str],
    quiz: dict[str, Any],
    before: list[str],
    ids: list[str],
) -> None:
    response = await put_order(client, auth, quiz, ids)

    assert response.status_code == 422, response.text
    body = response.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert "questions" in body["details"]["fields"]
    assert await _order(client, auth, quiz) == before


async def test_foreign_question_rejected(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any], questions: list[str]
) -> None:
    bob = await auth_for(client, "bob")
    foreign = (await create(client, bob, single()))["id"]
    await put_order(client, alice, quiz, questions[:2])

    await _assert_rejected(client, alice, quiz, questions[:2], [questions[2], foreign])


async def test_missing_question_rejected(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any], questions: list[str]
) -> None:
    await put_order(client, alice, quiz, questions)

    await _assert_rejected(client, alice, quiz, questions, [questions[0], str(uuid.uuid4())])


async def test_duplicate_rejected(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any], questions: list[str]
) -> None:
    a, b, _ = questions
    await put_order(client, alice, quiz, [a, b])

    await _assert_rejected(client, alice, quiz, [a, b], [b, a, b])


async def test_too_many_rejected(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any]
) -> None:
    response = await put_order(client, alice, quiz, [str(uuid.uuid4()) for _ in range(201)])

    assert response.status_code == 422


async def test_put_updates_card_count(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any], questions: list[str]
) -> None:
    await put_order(client, alice, quiz, questions)

    cards = (await client.get(QUIZZES, headers=alice)).json()

    assert cards[0]["question_count"] == 3


async def test_delete_quiz_keeps_questions(
    client: AsyncClient,
    alice: dict[str, str],
    quiz: dict[str, Any],
    questions: list[str],
    session: AsyncSession,
) -> None:
    await put_order(client, alice, quiz, questions)

    assert (await client.delete(quiz_url(quiz), headers=alice)).status_code == 204

    links = await session.scalar(
        text("SELECT count(*) FROM quiz_questions WHERE quiz_id = :id"), {"id": quiz["id"]}
    )
    assert links == 0
    for qid in questions:
        assert (await client.get(f"{QUESTIONS}/{qid}", headers=alice)).status_code == 200


async def test_question_in_quiz_cannot_be_deleted(
    client: AsyncClient, alice: dict[str, str], quiz: dict[str, Any], questions: list[str]
) -> None:
    await put_order(client, alice, quiz, questions[:1])

    response = await client.delete(f"{QUESTIONS}/{questions[0]}", headers=alice)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "QUESTION_IN_USE"
    assert (await client.get(f"{QUESTIONS}/{questions[0]}", headers=alice)).status_code == 200
    assert await _order(client, alice, quiz) == questions[:1]
