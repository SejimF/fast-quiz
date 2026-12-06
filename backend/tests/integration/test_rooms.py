from typing import Any

import pytest
from httpx import AsyncClient

from tests.integration.questions_helpers import auth_for, create, single
from tests.integration.quizzes_helpers import create_quiz, put_order

ROOMS = "/api/v1/rooms"


@pytest.fixture
async def host(client: AsyncClient) -> dict[str, str]:
    return await auth_for(client, "alice")


@pytest.fixture
async def quiz(client: AsyncClient, host: dict[str, str]) -> dict[str, Any]:
    quiz = await create_quiz(client, host)
    question = await create(client, host, single())
    response = await put_order(client, host, quiz, [question["id"]])
    assert response.status_code == 200
    return response.json()


async def test_create_room(client: AsyncClient, host: dict[str, str], quiz: dict[str, Any]) -> None:
    response = await client.post(ROOMS, headers=host, json={"quiz_id": quiz["id"]})
    assert response.status_code == 201
    room = response.json()
    assert room["status"] == "lobby"
    assert len(room["code"]) == 6
    assert room["players"][0]["id"] == room["host_id"]
    assert room["players"][0]["is_ready"] is False
    assert room["settings"]["default_time_limit_sec"] == quiz["default_time_limit_sec"]
    assert "is_correct" not in response.text

    read = await client.get(f'{ROOMS}/{room["id"]}', headers=host)
    assert read.json() == room
    second = await client.post(ROOMS, headers=host, json={"quiz_id": quiz["id"]})
    assert second.status_code == 201
    assert second.json()["code"] != room["code"]


async def test_create_room_requires_questions(client: AsyncClient, host: dict[str, str]) -> None:
    quiz = await create_quiz(client, host)
    response = await client.post(ROOMS, headers=host, json={"quiz_id": quiz["id"]})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.fixture
async def room(
    client: AsyncClient, host: dict[str, str], quiz: dict[str, Any]
) -> dict[str, Any]:
    response = await client.post(ROOMS, headers=host, json={"quiz_id": quiz["id"]})
    assert response.status_code == 201
    return response.json()


async def test_join_ready_leave_and_kick(
    client: AsyncClient, host: dict[str, str], room: dict[str, Any]
) -> None:
    url = f'{ROOMS}/{room["id"]}'
    guest = await auth_for(client, "bob")
    lookup = await client.get(f'{ROOMS}/by-code/{room["code"].lower()}', headers=guest)
    assert lookup.json()["id"] == room["id"]
    joined = await client.post(f"{url}/join", headers=guest, json={"code": room["code"]})
    assert joined.status_code == 200
    user_id = next(player["id"] for player in joined.json()["players"] if player["id"] != room["host_id"])
    ready = await client.post(f"{url}/ready", headers=guest, json={"ready": True})
    assert ready.status_code == 200
    assert next(player for player in ready.json()["players"] if player["id"] == user_id)["is_ready"]
    assert (await client.post(f"{url}/leave", headers=guest)).status_code == 200
    assert (await client.post(f"{url}/join", headers=guest, json={"code": room["code"]})).status_code == 200
    assert (await client.delete(f"{url}/players/{user_id}", headers=host)).status_code == 200
    assert (await client.post(f"{url}/join", headers=guest, json={"code": room["code"]})).status_code == 403


async def test_invite_and_accept(
    client: AsyncClient, host: dict[str, str], room: dict[str, Any]
) -> None:
    url = f'{ROOMS}/{room["id"]}'
    guest = await auth_for(client, "bob")
    search = await client.get("/api/v1/users/search", headers=host, params={"q": "BO"})
    assert search.status_code == 200
    user_id = search.json()[0]["id"]
    payload = {"user_ids": [user_id]}
    assert (await client.post(f"{url}/invites", headers=guest, json=payload)).status_code == 403
    for _ in range(2):
        assert (await client.post(f"{url}/invites", headers=host, json=payload)).status_code == 200
    inbox = await client.get("/api/v1/invites", headers=guest)
    [invite] = inbox.json()
    assert invite["room_id"] == room["id"]
    assert (await client.get(f"{url}/subscription-token", headers=guest)).status_code == 403
    accepted = await client.post(f'/api/v1/invites/{invite["id"]}/accept', headers=guest)
    assert accepted.status_code == 200
    assert {player["id"] for player in accepted.json()["players"]} == {room["host_id"], user_id}
    assert (await client.get(f"{url}/subscription-token", headers=guest)).status_code == 200


async def test_start_requires_host_and_readiness(
    client: AsyncClient, host: dict[str, str], room: dict[str, Any]
) -> None:
    url = f'{ROOMS}/{room["id"]}'
    guest = await auth_for(client, "bob")
    assert (await client.post(f"{url}/start", headers=guest)).status_code == 403
    blocked = await client.post(f"{url}/start", headers=host)
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "NOT_ALL_READY"
    await client.post(f"{url}/ready", headers=host, json={"ready": True})
    started = await client.post(f"{url}/start", headers=host)
    assert started.status_code == 200
    assert started.json()["status"] == "countdown"
    blocked = await client.post(f"{url}/join", headers=guest, json={"code": room["code"]})
    assert blocked.json()["error"]["code"] == "ROOM_NOT_IN_LOBBY"
    cancelled = await client.post(f"{url}/cancel", headers=host)
    assert cancelled.json()["status"] == "cancelled"
