"""POST /questions/{id}/publish and /unpublish (TASK-005, AC1)."""

import uuid
from typing import Any

import pytest
from httpx import AsyncClient

from tests.integration.library_helpers import publish, unpublish
from tests.integration.questions_helpers import QUESTIONS, auth_for, create, multiple, single


@pytest.fixture
async def alice(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "alice")


@pytest.fixture
async def question(client: AsyncClient, alice: dict[str, str]) -> dict[str, Any]:
    return await create(client, alice, multiple())


async def test_publish_and_unpublish(
    client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    response = await publish(client, alice, question["id"])

    assert response.status_code == 200, response.text
    assert response.json()["is_public"] is True
    stored = await client.get(f"{QUESTIONS}/{question['id']}", headers=alice)
    assert stored.json()["is_public"] is True

    response = await unpublish(client, alice, question["id"])

    assert response.status_code == 200, response.text
    assert response.json()["is_public"] is False


async def test_publish_is_idempotent(
    client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    await publish(client, alice, question["id"])

    response = await publish(client, alice, question["id"])

    assert response.status_code == 200
    assert response.json()["is_public"] is True


async def test_publish_without_category_rejected(
    client: AsyncClient, alice: dict[str, str]
) -> None:
    question = await create(client, alice, single())

    response = await publish(client, alice, question["id"])

    assert response.status_code == 422, response.text
    body = response.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert "category" in body["details"]["fields"]
    stored = await client.get(f"{QUESTIONS}/{question['id']}", headers=alice)
    assert stored.json()["is_public"] is False


async def test_public_question_keeps_category(
    client: AsyncClient, alice: dict[str, str], question: dict[str, Any]
) -> None:
    await publish(client, alice, question["id"])

    response = await client.patch(
        f"{QUESTIONS}/{question['id']}", json={"category": None}, headers=alice
    )

    assert response.status_code == 422, response.text
    assert "category" in response.json()["error"]["details"]["fields"]
    stored = await client.get(f"{QUESTIONS}/{question['id']}", headers=alice)
    assert stored.json()["category"] is not None


@pytest.mark.parametrize("action", [publish, unpublish])
async def test_foreign_or_missing_question_is_404(
    client: AsyncClient, alice: dict[str, str], question: dict[str, Any], action: Any
) -> None:
    bob = await auth_for(client, "bob")

    assert (await action(client, bob, question["id"])).status_code == 404
    assert (await action(client, alice, str(uuid.uuid4()))).status_code == 404


async def test_publish_requires_auth(client: AsyncClient, question: dict[str, Any]) -> None:
    assert (await publish(client, {}, question["id"])).status_code == 401
