"""GET /library/questions hides correctness (TASK-005, AC2)."""

from httpx import AsyncClient

from tests.integration.library_helpers import LIBRARY, SECRET_KEYS, create_public, keys_of
from tests.integration.questions_helpers import auth_for, multiple, single, text_question

CATEGORY = {"id": None, "name": "География"}


async def test_library_json_has_no_correctness_fields(client: AsyncClient) -> None:
    alice = await auth_for(client, "alice")
    await create_public(client, alice, multiple())
    await create_public(client, alice, single(category=CATEGORY, explanation="Очевидно"))
    await create_public(client, alice, text_question(category=CATEGORY))

    response = await client.get(LIBRARY)

    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["items"]) == 3
    assert keys_of(body) & SECRET_KEYS == set()


async def test_public_card_shape(client: AsyncClient) -> None:
    alice = await auth_for(client, "alice")
    await create_public(client, alice, multiple())

    item = (await client.get(LIBRARY)).json()["items"][0]

    assert item["text"] == "Какие из этих СУБД реляционные?"
    assert item["type"] == "multiple"
    assert item["category"]["name"] == "Базы данных"
    assert item["tags"] == ["backend", "sql"]
    assert [o["text"] for o in item["options"]] == ["PostgreSQL", "MongoDB", "MySQL"]
    assert item["author"]["display_name"]
    assert item["time_limit_sec"] == 20
    assert item["points"] == 1000
