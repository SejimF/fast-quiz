from typing import Any

from httpx import AsyncClient

from tests.integration.auth_helpers import bearer, register

QUESTIONS = "/api/v1/questions"
MINE = "/api/v1/questions/mine"


def single(**override: Any) -> dict[str, Any]:
    return {
        "type": "single",
        "text": "Столица России?",
        "options": [
            {"text": "Москва", "is_correct": True},
            {"text": "Казань", "is_correct": False},
        ],
        **override,
    }


def multiple(**override: Any) -> dict[str, Any]:
    return {
        "type": "multiple",
        "text": "Какие из этих СУБД реляционные?",
        "category": {"id": None, "name": "Базы данных"},
        "tags": ["sql", "backend"],
        "options": [
            {"text": "PostgreSQL", "is_correct": True},
            {"text": "MongoDB", "is_correct": False},
            {"text": "MySQL", "is_correct": True},
        ],
        "time_limit_sec": 20,
        "points": 1000,
        "explanation": "MongoDB — документная СУБД.",
        **override,
    }


def text_question(**override: Any) -> dict[str, Any]:
    return {
        "type": "text",
        "text": "Столица России?",
        "text_answers": ["Москва", "  «г. Москва»  "],
        "text_check": {"case_sensitive": False, "fuzzy_distance": 1},
        **override,
    }


async def auth_for(client: AsyncClient, username: str) -> dict[str, str]:
    response = await register(client, email=f"{username}@example.com", username=username)
    return bearer(response.json()["access_token"])


async def create(client: AsyncClient, auth: dict[str, str], payload: dict[str, Any]) -> Any:
    response = await client.post(QUESTIONS, json=payload, headers=auth)
    assert response.status_code == 201, response.text
    return response.json()
