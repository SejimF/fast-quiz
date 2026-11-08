from typing import Any

import pytest
from httpx import AsyncClient

from tests.integration.questions_helpers import (
    MINE,
    auth_for,
    create,
    multiple,
    single,
    text_question,
)


@pytest.fixture
async def seeded(client: AsyncClient) -> dict[str, Any]:
    """Alice: 4 questions across types, categories and tags. Bob: 1 question."""
    alice = await auth_for(client, "alice")
    bob = await auth_for(client, "bob")
    created = {
        "capital": await create(
            client, alice, single(category={"name": "География"}, tags=["europe"])
        ),
        "dbms": await create(client, alice, multiple()),  # Базы данных, [sql, backend]
        "text": await create(
            client,
            alice,
            text_question(text="Столица Франции?", category={"name": "География"}, tags=["europe"]),
        ),
        "sql": await create(
            client, alice, single(text="Что делает SELECT?", tags=["sql"], category=None)
        ),
    }
    await create(client, bob, single(text="Bob's capital question", tags=["europe"]))
    return {"alice": alice, "ids": {k: v["id"] for k, v in created.items()}, "q": created}


async def _ids(client: AsyncClient, seeded: dict[str, Any], **params: Any) -> list[str]:
    response = await client.get(MINE, params=params, headers=seeded["alice"])
    assert response.status_code == 200, response.text
    return [item["id"] for item in response.json()["items"]]


def _names(seeded: dict[str, Any], ids: list[str]) -> list[str]:
    by_id = {v: k for k, v in seeded["ids"].items()}
    return [by_id[i] for i in ids]


async def test_lists_only_own_questions_newest_first(
    client: AsyncClient, seeded: dict[str, Any]
) -> None:
    response = await client.get(MINE, headers=seeded["alice"])

    body = response.json()
    assert body["total"] == 4
    assert _names(seeded, [i["id"] for i in body["items"]]) == ["sql", "text", "dbms", "capital"]
    assert body["items"][0]["options"][0]["is_correct"] is True  # author sees answers


async def test_filter_by_type(client: AsyncClient, seeded: dict[str, Any]) -> None:
    assert _names(seeded, await _ids(client, seeded, type="single")) == ["sql", "capital"]
    assert _names(seeded, await _ids(client, seeded, type="text")) == ["text"]


async def test_filter_by_category(client: AsyncClient, seeded: dict[str, Any]) -> None:
    geography = seeded["q"]["capital"]["category"]["id"]

    assert _names(seeded, await _ids(client, seeded, category=geography)) == ["text", "capital"]


async def test_filter_by_tag_case_insensitive(client: AsyncClient, seeded: dict[str, Any]) -> None:
    assert _names(seeded, await _ids(client, seeded, tag="SQL")) == ["sql", "dbms"]
    assert await _ids(client, seeded, tag="unknown") == []


async def test_search_by_text(client: AsyncClient, seeded: dict[str, Any]) -> None:
    assert _names(seeded, await _ids(client, seeded, q="столица")) == ["text", "capital"]
    assert _names(seeded, await _ids(client, seeded, q="select")) == ["sql"]
    assert await _ids(client, seeded, q="%") == []


async def test_filters_combine(client: AsyncClient, seeded: dict[str, Any]) -> None:
    geography = seeded["q"]["capital"]["category"]["id"]

    combined = await _ids(
        client, seeded, type="single", category=geography, tag="europe", q="России"
    )
    assert _names(seeded, combined) == ["capital"]
    assert await _ids(client, seeded, type="text", tag="sql") == []


async def test_pagination(client: AsyncClient, seeded: dict[str, Any]) -> None:
    first = (await client.get(MINE, params={"limit": 3}, headers=seeded["alice"])).json()
    second = (
        await client.get(MINE, params={"limit": 3, "offset": 3}, headers=seeded["alice"])
    ).json()

    assert first["total"] == second["total"] == 4
    assert _names(seeded, [i["id"] for i in first["items"]]) == ["sql", "text", "dbms"]
    assert _names(seeded, [i["id"] for i in second["items"]]) == ["capital"]


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"type": "essay"}, {"category": "nope"}],
)
async def test_invalid_filters_rejected(
    client: AsyncClient, seeded: dict[str, Any], params: dict[str, Any]
) -> None:
    response = await client.get(MINE, params=params, headers=seeded["alice"])

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
