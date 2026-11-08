from typing import Any

from httpx import AsyncClient, Response

from tests.integration.questions_helpers import QUESTIONS, create

LIBRARY = "/api/v1/library/questions"

# Keys that reveal the answer; none may appear anywhere in a public payload.
SECRET_KEYS = {"is_correct", "text_answers", "text_check", "normalized", "explanation"}


async def publish(client: AsyncClient, auth: dict[str, str], question_id: str) -> Response:
    return await client.post(f"{QUESTIONS}/{question_id}/publish", headers=auth)


async def unpublish(client: AsyncClient, auth: dict[str, str], question_id: str) -> Response:
    return await client.post(f"{QUESTIONS}/{question_id}/unpublish", headers=auth)


async def create_public(
    client: AsyncClient, auth: dict[str, str], payload: dict[str, Any]
) -> dict[str, Any]:
    question: dict[str, Any] = await create(client, auth, payload)
    response = await publish(client, auth, question["id"])
    assert response.status_code == 200, response.text
    return question


async def copy(
    client: AsyncClient, auth: dict[str, str], question_id: str, **body: Any
) -> Response:
    return await client.post(f"{LIBRARY}/{question_id}/copy", json=body, headers=auth)


def keys_of(value: Any) -> set[str]:
    """All dict keys at any depth."""
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys_of(v)}
    if isinstance(value, list):
        return {k for item in value for k in keys_of(item)}
    return set()
