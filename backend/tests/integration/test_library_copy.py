"""POST /library/questions/{id}/copy (TASK-005, AC6, AC7, edge case: copy independence)."""

import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.integration.library_helpers import copy, create_public, unpublish
from tests.integration.questions_helpers import (
    QUESTIONS,
    auth_for,
    create,
    multiple,
    single,
    text_question,
)
from tests.integration.quizzes_helpers import create_quiz, put_order, quiz_url


@pytest.fixture
async def alice(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "alice")


@pytest.fixture
async def bob(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "bob")


@pytest.fixture
async def source(client: AsyncClient, alice: dict[str, str]) -> dict[str, Any]:
    return await create_public(client, alice, multiple())


async def _quiz_ids(client: AsyncClient, auth: dict[str, str], quiz: dict[str, Any]) -> list[str]:
    return [q["id"] for q in (await client.get(quiz_url(quiz), headers=auth)).json()["questions"]]


async def _question_count(session: AsyncSession) -> int:
    return int(await session.scalar(text("SELECT count(*) FROM questions")) or 0)


_COPIED = ("type", "text", "explanation", "category", "tags", "time_limit_sec", "points")


async def test_copy_belongs_to_user_with_answers(
    client: AsyncClient, bob: dict[str, str], source: dict[str, Any]
) -> None:
    response = await copy(client, bob, source["id"])

    assert response.status_code == 200, response.text
    copied = response.json()
    assert copied["id"] != source["id"]
    assert copied["is_public"] is False
    assert {k: copied[k] for k in _COPIED} == {k: source[k] for k in _COPIED}
    assert [(o["text"], o["is_correct"]) for o in copied["options"]] == [
        (o["text"], o["is_correct"]) for o in source["options"]
    ]
    stored = await client.get(f"{QUESTIONS}/{copied['id']}", headers=bob)
    assert stored.status_code == 200
    assert stored.json()["author_id"] == copied["author_id"] != source["author_id"]


async def test_copy_keeps_source_id(
    client: AsyncClient, bob: dict[str, str], source: dict[str, Any], session: AsyncSession
) -> None:
    copied = (await copy(client, bob, source["id"])).json()

    source_id = await session.scalar(
        text("SELECT source_question_id FROM questions WHERE id = :id"), {"id": copied["id"]}
    )
    assert str(source_id) == source["id"]


async def test_copy_text_question_keeps_answers(
    client: AsyncClient, alice: dict[str, str], bob: dict[str, str]
) -> None:
    source = await create_public(
        client, alice, text_question(category={"id": None, "name": "География"})
    )

    copied = (await copy(client, bob, source["id"])).json()

    assert copied["text_answers"] == source["text_answers"]
    assert copied["text_check"] == source["text_check"]


async def test_copy_into_quiz_appends(
    client: AsyncClient, bob: dict[str, str], source: dict[str, Any]
) -> None:
    quiz = await create_quiz(client, bob)
    own = (await create(client, bob, single()))["id"]
    await put_order(client, bob, quiz, [own])

    copied = (await copy(client, bob, source["id"], quiz_id=quiz["id"])).json()

    assert await _quiz_ids(client, bob, quiz) == [own, copied["id"]]


async def test_foreign_or_missing_quiz_rejected_without_copy(
    client: AsyncClient,
    alice: dict[str, str],
    bob: dict[str, str],
    source: dict[str, Any],
    session: AsyncSession,
) -> None:
    alices_quiz = await create_quiz(client, alice)
    before = await _question_count(session)

    for quiz_id in (alices_quiz["id"], str(uuid.uuid4())):
        response = await copy(client, bob, source["id"], quiz_id=quiz_id)
        assert response.status_code == 404, response.text

    assert await _question_count(session) == before
    assert await _quiz_ids(client, alice, alices_quiz) == []


async def test_non_public_or_missing_source_is_404(
    client: AsyncClient, alice: dict[str, str], bob: dict[str, str], source: dict[str, Any]
) -> None:
    draft = await create(client, alice, multiple())
    await unpublish(client, alice, source["id"])

    for question_id in (draft["id"], source["id"], str(uuid.uuid4())):
        assert (await copy(client, bob, question_id)).status_code == 404


async def test_guest_cannot_copy(client: AsyncClient, source: dict[str, Any]) -> None:
    assert (await copy(client, {}, source["id"])).status_code == 401


async def test_copy_is_independent_of_source(
    client: AsyncClient, alice: dict[str, str], bob: dict[str, str], source: dict[str, Any]
) -> None:
    copied = (await copy(client, bob, source["id"])).json()

    await client.patch(
        f"{QUESTIONS}/{source['id']}",
        json={"text": "Изменено", "options": [{"text": "Да", "is_correct": True}, {"text": "Нет"}]},
        headers=alice,
    )
    assert (await client.delete(f"{QUESTIONS}/{source['id']}", headers=alice)).status_code == 204

    stored = (await client.get(f"{QUESTIONS}/{copied['id']}", headers=bob)).json()
    assert stored == copied


async def test_own_question_is_returned_not_copied(
    client: AsyncClient, alice: dict[str, str], source: dict[str, Any], session: AsyncSession
) -> None:
    quiz = await create_quiz(client, alice)
    before = await _question_count(session)

    first = await copy(client, alice, source["id"], quiz_id=quiz["id"])
    again = await copy(client, alice, source["id"], quiz_id=quiz["id"])

    assert first.status_code == again.status_code == 200
    assert first.json()["id"] == source["id"]
    assert await _question_count(session) == before
    assert await _quiz_ids(client, alice, quiz) == [source["id"]]
