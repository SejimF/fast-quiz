from typing import Any

from httpx import AsyncClient

QUIZZES = "/api/v1/quizzes"


def quiz_url(quiz: dict[str, Any]) -> str:
    return f"{QUIZZES}/{quiz['id']}"


def order_url(quiz: dict[str, Any]) -> str:
    return f"{QUIZZES}/{quiz['id']}/questions"


async def create_quiz(client: AsyncClient, auth: dict[str, str], **payload: Any) -> dict[str, Any]:
    response = await client.post(QUIZZES, json={"title": "Тест", **payload}, headers=auth)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


async def put_order(
    client: AsyncClient, auth: dict[str, str], quiz: dict[str, Any], ids: list[str]
) -> Any:
    return await client.put(order_url(quiz), json=ids, headers=auth)
