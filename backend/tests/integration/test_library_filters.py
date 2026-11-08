"""Library visibility, filters, search and cursor pagination (TASK-005, AC3, AC4, AC5)."""

from typing import Any

import pytest
from httpx import AsyncClient

from tests.integration.library_helpers import LIBRARY, create_public, unpublish
from tests.integration.questions_helpers import QUESTIONS, auth_for, create, single

GEO = {"id": None, "name": "География"}
HISTORY = {"id": None, "name": "История"}


@pytest.fixture
async def alice(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "alice")


async def _texts(client: AsyncClient, **params: Any) -> list[str]:
    response = await client.get(LIBRARY, params=params)
    assert response.status_code == 200, response.text
    return [item["text"] for item in response.json()["items"]]


async def test_only_public_live_questions(client: AsyncClient, alice: dict[str, str]) -> None:
    await create(client, alice, single(text="Черновик", category=GEO))
    shown = await create_public(client, alice, single(text="Опубликован", category=GEO))
    hidden = await create_public(client, alice, single(text="Снят", category=GEO))
    deleted = await create_public(client, alice, single(text="Удалён", category=GEO))

    await unpublish(client, alice, hidden["id"])
    await client.delete(f"{QUESTIONS}/{deleted['id']}", headers=alice)

    assert await _texts(client) == [shown["text"]]


@pytest.fixture
async def catalog(client: AsyncClient, alice: dict[str, str]) -> dict[str, str]:
    """Four public questions; returns category ids by name."""
    geo = await create_public(
        client, alice, single(text="Столица Франции?", category=GEO, tags=["европа", "столицы"])
    )
    await create_public(client, alice, single(text="Река в Париже?", category=GEO, tags=["европа"]))
    history = await create_public(
        client, alice, single(text="Столица Руси в 1300?", category=HISTORY, tags=["столицы"])
    )
    await create_public(client, alice, single(text="Год Бородина?", category=HISTORY))
    return {"geo": geo["category"]["id"], "history": history["category"]["id"]}


async def test_filter_by_category(client: AsyncClient, catalog: dict[str, str]) -> None:
    assert set(await _texts(client, category=catalog["history"])) == {
        "Столица Руси в 1300?",
        "Год Бородина?",
    }


async def test_filter_requires_all_tags(client: AsyncClient, catalog: dict[str, str]) -> None:
    assert set(await _texts(client, tags=["европа"])) == {"Столица Франции?", "Река в Париже?"}
    assert await _texts(client, tags=["европа", "столицы"]) == ["Столица Франции?"]
    assert await _texts(client, **{"tags[]": ["европа", "столицы"]}) == ["Столица Франции?"]
    assert await _texts(client, tags=["нет-такого"]) == []


async def test_search(client: AsyncClient, catalog: dict[str, str]) -> None:
    assert set(await _texts(client, q="столица")) == {"Столица Франции?", "Столица Руси в 1300?"}


async def test_filters_combined(client: AsyncClient, catalog: dict[str, str]) -> None:
    assert await _texts(client, q="столица", tags=["столицы"], category=catalog["geo"]) == [
        "Столица Франции?"
    ]
    assert await _texts(client, q="река", category=catalog["history"]) == []


async def test_sort(client: AsyncClient, catalog: dict[str, str]) -> None:
    newest = await _texts(client)

    assert newest[0] == "Год Бородина?"
    assert await _texts(client, sort="old") == list(reversed(newest))


@pytest.mark.parametrize(
    "params", [{"sort": "popular"}, {"cursor": "not-a-cursor"}, {"limit": 0}, {"limit": 51}]
)
async def test_bad_params_rejected(client: AsyncClient, params: dict[str, Any]) -> None:
    response = await client.get(LIBRARY, params=params)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


async def _walk(client: AsyncClient, between: Any = None, **params: Any) -> tuple[list[str], int]:
    """All pages; `between` runs after each page. Returns ids and page count."""
    ids: list[str] = []
    cursor = None
    pages = 0
    while True:
        query = {**params, **({"cursor": cursor} if cursor else {})}
        body = (await client.get(LIBRARY, params=query)).json()
        ids += [item["id"] for item in body["items"]]
        pages += 1
        cursor = body["next_cursor"]
        if cursor is None:
            return ids, pages
        if between:
            await between(pages)


@pytest.mark.parametrize("sort", ["new", "old"])
async def test_cursor_walks_all_without_duplicates(
    client: AsyncClient, alice: dict[str, str], sort: str
) -> None:
    created = [
        (await create_public(client, alice, single(text=f"Вопрос {n}", category=GEO)))["id"]
        for n in range(7)
    ]

    ids, pages = await _walk(client, limit=3, sort=sort)

    assert pages == 3
    assert ids == (list(reversed(created)) if sort == "new" else created)


async def test_inserts_between_pages_do_not_break_the_walk(
    client: AsyncClient, alice: dict[str, str]
) -> None:
    created = [
        (await create_public(client, alice, single(text=f"Вопрос {n}", category=GEO)))["id"]
        for n in range(7)
    ]

    async def publish_more(page: int) -> None:
        await create_public(client, alice, single(text=f"Новый {page}", category=GEO))

    ids, _ = await _walk(client, between=publish_more, limit=3)

    assert ids == list(reversed(created))
