from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.integration.auth_helpers import bearer, register

CATEGORIES = "/api/v1/categories"
TAGS = "/api/v1/tags"


@pytest.fixture
async def auth(client: AsyncClient) -> dict[str, str]:
    return bearer((await register(client)).json()["access_token"])


async def _create(client: AsyncClient, auth: dict[str, str], name: str) -> Any:
    return await client.post(CATEGORIES, json={"name": name}, headers=auth)


async def test_create_category(client: AsyncClient, auth: dict[str, str]) -> None:
    response = await _create(client, auth, "  Базы  данных ")

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Базы данных"
    assert body["slug"] == "базы данных"
    assert body["is_system"] is False


async def test_duplicate_by_slug_returns_existing(
    client: AsyncClient, auth: dict[str, str], session: AsyncSession
) -> None:
    existing = (await _create(client, auth, "базы данных")).json()

    response = await _create(client, auth, "  Базы  данных ")

    assert response.status_code == 200
    assert response.json() == existing
    count = await session.scalar(text("SELECT count(*) FROM categories"))
    assert count == 1


async def test_yo_and_case_are_the_same_category(client: AsyncClient, auth: dict[str, str]) -> None:
    first = (await _create(client, auth, "Ёлки")).json()

    assert (await _create(client, auth, "ЕЛКИ")).json()["id"] == first["id"]


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
async def test_invalid_category_name(client: AsyncClient, auth: dict[str, str], name: str) -> None:
    response = await _create(client, auth, name)

    assert response.status_code == 422
    assert set(response.json()["error"]["details"]["fields"]) == {"name"}


async def test_list_all_categories(client: AsyncClient, auth: dict[str, str]) -> None:
    for name in ("Математика", "Базы данных", "История"):
        await _create(client, auth, name)

    response = await client.get(CATEGORIES, headers=auth)

    assert response.status_code == 200
    assert [c["name"] for c in response.json()] == ["Базы данных", "История", "Математика"]


async def test_autocomplete_prefix_first_then_substring(
    client: AsyncClient, auth: dict[str, str]
) -> None:
    for name in ("Реляционные базы данных", "Базы данных", "Базовая математика", "История"):
        await _create(client, auth, name)

    response = await client.get(CATEGORIES, params={"q": " БАЗ"}, headers=auth)

    names = [c["name"] for c in response.json()]
    assert names == ["Базовая математика", "Базы данных", "Реляционные базы данных"]


async def test_autocomplete_finds_word_in_the_middle(
    client: AsyncClient, auth: dict[str, str]
) -> None:
    await _create(client, auth, "Базы данных")

    response = await client.get(CATEGORIES, params={"q": "данных"}, headers=auth)

    assert [c["name"] for c in response.json()] == ["Базы данных"]


async def test_autocomplete_returns_at_most_10(client: AsyncClient, auth: dict[str, str]) -> None:
    for i in range(12):
        await _create(client, auth, f"Тема {i:02d}")

    response = await client.get(CATEGORIES, params={"q": "тема"}, headers=auth)

    assert len(response.json()) == 10


async def test_autocomplete_treats_like_wildcards_literally(
    client: AsyncClient, auth: dict[str, str]
) -> None:
    await _create(client, auth, "Базы данных")

    response = await client.get(CATEGORIES, params={"q": "%"}, headers=auth)

    assert response.json() == []


async def test_new_category_appears_in_autocomplete_immediately(
    client: AsyncClient, auth: dict[str, str]
) -> None:
    await _create(client, auth, "Базы данных")
    assert len((await client.get(CATEGORIES, params={"q": "баз"}, headers=auth)).json()) == 1

    await _create(client, auth, "Базовая математика")

    assert len((await client.get(CATEGORIES, params={"q": "баз"}, headers=auth)).json()) == 2


async def test_tag_autocomplete(
    client: AsyncClient, auth: dict[str, str], session: AsyncSession
) -> None:
    await session.execute(
        text("INSERT INTO tags (name) VALUES ('sql'), ('nosql'), ('postgres'), ('python')")
    )

    response = await client.get(TAGS, params={"q": "SQ"}, headers=auth)

    assert response.status_code == 200
    assert [t["name"] for t in response.json()] == ["sql", "nosql"]


@pytest.mark.parametrize(
    ("method", "url"),
    [("GET", CATEGORIES), ("POST", CATEGORIES), ("GET", TAGS)],
)
async def test_catalog_requires_auth(client: AsyncClient, method: str, url: str) -> None:
    response = await client.request(method, url, json={"name": "x"})

    assert response.status_code == 401
