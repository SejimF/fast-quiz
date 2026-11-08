from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.integration.questions_helpers import (
    QUESTIONS,
    auth_for,
    create,
    multiple,
    single,
    text_question,
)


@pytest.fixture
async def alice(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "alice")


@pytest.fixture
async def bob(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "bob")


def _url(question: dict[str, Any]) -> str:
    return f"{QUESTIONS}/{question['id']}"


# --- create ---


async def test_create_multiple_with_category_and_tags(
    client: AsyncClient, alice: dict[str, str]
) -> None:
    body = await create(client, alice, multiple(tags=["SQL", "backend", "sql"]))

    assert body["type"] == "multiple"
    assert body["text"] == "Какие из этих СУБД реляционные?"
    assert body["category"]["name"] == "Базы данных"
    assert sorted(body["tags"]) == ["backend", "sql"]
    assert [(o["text"], o["is_correct"], o["position"]) for o in body["options"]] == [
        ("PostgreSQL", True, 0),
        ("MongoDB", False, 1),
        ("MySQL", True, 2),
    ]
    assert body["text_answers"] == []
    assert body["text_check"] is None
    assert body["time_limit_sec"] == 20
    assert body["points"] == 1000
    assert body["explanation"] == "MongoDB — документная СУБД."
    assert body["is_public"] is False


async def test_create_single_without_category(client: AsyncClient, alice: dict[str, str]) -> None:
    body = await create(client, alice, single())

    assert body["category"] is None
    assert body["tags"] == []
    assert body["time_limit_sec"] is None


async def test_create_text_stores_normalized_answers(
    client: AsyncClient, alice: dict[str, str], session: AsyncSession
) -> None:
    body = await create(client, alice, text_question())

    assert body["text_answers"] == ["Москва", "«г. Москва»"]
    assert body["text_check"] == {"case_sensitive": False, "fuzzy_distance": 1}
    assert body["options"] == []
    rows = await session.execute(
        text("SELECT answer, normalized FROM question_text_answers WHERE question_id = :id"),
        {"id": body["id"]},
    )
    assert {tuple(row) for row in rows} == {("Москва", "москва"), ("«г. Москва»", "г. москва")}


async def test_case_sensitive_text_keeps_case_in_normalized(
    client: AsyncClient, alice: dict[str, str], session: AsyncSession
) -> None:
    payload = text_question(
        text_answers=["Ёлка"], text_check={"case_sensitive": True, "fuzzy_distance": 0}
    )
    body = await create(client, alice, payload)

    normalized = await session.scalar(
        text("SELECT normalized FROM question_text_answers WHERE question_id = :id"),
        {"id": body["id"]},
    )
    assert normalized == "Елка"


async def test_create_with_existing_category_by_id(
    client: AsyncClient, alice: dict[str, str]
) -> None:
    category = (
        await client.post("/api/v1/categories", json={"name": "История"}, headers=alice)
    ).json()

    body = await create(client, alice, single(category={"id": category["id"]}))

    assert body["category"]["id"] == category["id"]


async def test_category_by_name_is_deduplicated(
    client: AsyncClient, alice: dict[str, str], session: AsyncSession
) -> None:
    first = await create(client, alice, single(category={"name": "базы данных"}))
    second = await create(client, alice, single(category={"name": "  Базы  данных "}))

    assert first["category"]["id"] == second["category"]["id"]
    assert await session.scalar(text("SELECT count(*) FROM categories")) == 1


async def test_unknown_category_id_rejected(client: AsyncClient, alice: dict[str, str]) -> None:
    payload = single(category={"id": "01900000-0000-7000-8000-00000000dead"})

    response = await client.post(QUESTIONS, json=payload, headers=alice)

    assert response.status_code == 422
    assert set(response.json()["error"]["details"]["fields"]) == {"category"}


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        (
            single(options=[{"text": "a", "is_correct": True}, {"text": "b", "is_correct": True}]),
            "options",
        ),
        (single(options=[{"text": "a", "is_correct": True}]), "options"),
        (multiple(options=[{"text": "a"}, {"text": "b"}]), "options"),
        (multiple(options=[{"text": "a", "is_correct": True}]), "options"),
        (text_question(text_answers=[]), "text_answers"),
        (single(text="x" * 2001), "text"),
        (single(tags=["x" * 33]), "tags"),
    ],
)
async def test_invalid_question_rejected(
    client: AsyncClient, alice: dict[str, str], payload: dict[str, Any], field: str
) -> None:
    response = await client.post(QUESTIONS, json=payload, headers=alice)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert field in error["details"]["fields"]


async def test_questions_require_auth(client: AsyncClient) -> None:
    assert (await client.post(QUESTIONS, json=single())).status_code == 401


# --- read ---


async def test_author_reads_question_with_answers(
    client: AsyncClient, alice: dict[str, str]
) -> None:
    created = await create(client, alice, multiple())

    response = await client.get(_url(created), headers=alice)

    assert response.status_code == 200
    assert response.json() == created


# --- update ---


async def test_patch_changes_only_given_fields(client: AsyncClient, alice: dict[str, str]) -> None:
    created = await create(client, alice, multiple())

    response = await client.patch(
        _url(created), json={"text": "Новый текст", "points": 500}, headers=alice
    )

    assert response.status_code == 200
    body = response.json()
    assert body["text"] == "Новый текст"
    assert body["points"] == 500
    assert body["options"] == created["options"]
    assert body["tags"] == created["tags"]
    assert body["updated_at"] >= created["updated_at"]


async def test_patch_replaces_options_and_tags(client: AsyncClient, alice: dict[str, str]) -> None:
    created = await create(client, alice, multiple())
    new_options = [{"text": "Oracle", "is_correct": True}, {"text": "Redis"}]

    body = (
        await client.patch(
            _url(created), json={"options": new_options, "tags": ["dbms"]}, headers=alice
        )
    ).json()

    assert [o["text"] for o in body["options"]] == ["Oracle", "Redis"]
    assert body["tags"] == ["dbms"]


async def test_patch_can_clear_category_and_time_limit(
    client: AsyncClient, alice: dict[str, str]
) -> None:
    created = await create(client, alice, multiple())

    body = (
        await client.patch(
            _url(created), json={"category": None, "time_limit_sec": None}, headers=alice
        )
    ).json()

    assert body["category"] is None
    assert body["time_limit_sec"] is None


async def test_patch_that_breaks_rules_is_rejected(
    client: AsyncClient, alice: dict[str, str]
) -> None:
    created = await create(client, alice, multiple())

    # multiple -> single keeps two correct options: invalid under the new type
    response = await client.patch(_url(created), json={"type": "single"}, headers=alice)

    assert response.status_code == 422
    assert set(response.json()["error"]["details"]["fields"]) == {"options"}
    unchanged = (await client.get(_url(created), headers=alice)).json()
    assert unchanged["type"] == "multiple"


async def test_patch_type_to_text_with_answers(
    client: AsyncClient, alice: dict[str, str], session: AsyncSession
) -> None:
    created = await create(client, alice, single())

    response = await client.patch(
        _url(created),
        json={"type": "text", "options": [], "text_answers": ["Москва"]},
        headers=alice,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["type"] == "text"
    assert body["options"] == []
    assert body["text_answers"] == ["Москва"]
    assert body["text_check"] == {"case_sensitive": False, "fuzzy_distance": 0}
    options_left = await session.scalar(
        text("SELECT count(*) FROM question_options WHERE question_id = :id"),
        {"id": created["id"]},
    )
    assert options_left == 0


async def test_patch_text_check_recomputes_normalized(
    client: AsyncClient, alice: dict[str, str], session: AsyncSession
) -> None:
    created = await create(client, alice, text_question(text_answers=["Москва"]))

    await client.patch(_url(created), json={"text_check": {"case_sensitive": True}}, headers=alice)

    normalized = await session.scalar(
        text("SELECT normalized FROM question_text_answers WHERE question_id = :id"),
        {"id": created["id"]},
    )
    assert normalized == "Москва"


# --- delete ---


async def test_delete_removes_question_completely(
    client: AsyncClient, alice: dict[str, str], session: AsyncSession
) -> None:
    created = await create(client, alice, multiple())

    response = await client.delete(_url(created), headers=alice)

    assert response.status_code == 204
    assert (await client.get(_url(created), headers=alice)).status_code == 404
    for table in ("questions", "question_options", "question_text_answers", "question_tags"):
        column = "id" if table == "questions" else "question_id"
        count = await session.scalar(
            text(f"SELECT count(*) FROM {table} WHERE {column} = :id"), {"id": created["id"]}
        )
        assert count == 0, table


# --- ownership (AC4: foreign questions are NOT_FOUND, decisions.md) ---


@pytest.mark.parametrize(
    ("method", "body"),
    [("GET", None), ("PATCH", {"text": "hacked"}), ("DELETE", None)],
)
async def test_foreign_question_is_not_found(
    client: AsyncClient,
    alice: dict[str, str],
    bob: dict[str, str],
    method: str,
    body: dict[str, str] | None,
) -> None:
    created = await create(client, alice, single())

    response = await client.request(method, _url(created), json=body, headers=bob)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    still_there = (await client.get(_url(created), headers=alice)).json()
    assert still_there["text"] == created["text"]


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
async def test_missing_question_is_not_found(
    client: AsyncClient, alice: dict[str, str], method: str
) -> None:
    url = f"{QUESTIONS}/01900000-0000-7000-8000-00000000dead"

    response = await client.request(method, url, json={"text": "x"}, headers=alice)

    assert response.status_code == 404
