import asyncio
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache_keys import room_state
from app.core.config import Settings
from app.core.db import get_session
from app.modules.realtime.service import create_realtime_service
from app.modules.rooms.service import RoomsService
from app.modules.rooms.status import RoomStatus
from tests.clock import FrozenClock
from tests.fakes import RecordingCentrifugo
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

    read = await client.get(f"{ROOMS}/{room['id']}", headers=host)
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
async def room(client: AsyncClient, host: dict[str, str], quiz: dict[str, Any]) -> dict[str, Any]:
    response = await client.post(ROOMS, headers=host, json={"quiz_id": quiz["id"]})
    assert response.status_code == 201
    return response.json()


async def test_join_ready_leave_and_kick(
    client: AsyncClient, host: dict[str, str], room: dict[str, Any]
) -> None:
    url = f"{ROOMS}/{room['id']}"
    guest = await auth_for(client, "bob")
    lookup = await client.get(f"{ROOMS}/by-code/{room['code'].lower()}", headers=guest)
    assert lookup.json()["id"] == room["id"]
    joined = await client.post(f"{url}/join", headers=guest, json={"code": room["code"]})
    assert joined.status_code == 200
    user_id = next(
        player["id"] for player in joined.json()["players"] if player["id"] != room["host_id"]
    )
    ready = await client.post(f"{url}/ready", headers=guest, json={"ready": True})
    assert ready.status_code == 200
    assert next(player for player in ready.json()["players"] if player["id"] == user_id)["is_ready"]
    assert (await client.post(f"{url}/leave", headers=guest)).status_code == 200
    assert (
        await client.post(f"{url}/join", headers=guest, json={"code": room["code"]})
    ).status_code == 200
    assert (await client.delete(f"{url}/players/{user_id}", headers=host)).status_code == 200
    assert (
        await client.post(f"{url}/join", headers=guest, json={"code": room["code"]})
    ).status_code == 403


async def test_invite_and_accept(
    client: AsyncClient, host: dict[str, str], room: dict[str, Any]
) -> None:
    url = f"{ROOMS}/{room['id']}"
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
    accepted = await client.post(f"/api/v1/invites/{invite['id']}/accept", headers=guest)
    assert accepted.status_code == 200
    assert {player["id"] for player in accepted.json()["players"]} == {room["host_id"], user_id}
    assert (await client.get(f"{url}/subscription-token", headers=guest)).status_code == 200


async def test_start_requires_host_and_readiness(
    client: AsyncClient, host: dict[str, str], room: dict[str, Any]
) -> None:
    url = f"{ROOMS}/{room['id']}"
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


async def test_room_event_payloads_and_cache(
    client: AsyncClient,
    app: FastAPI,
    host: dict[str, str],
    room: dict[str, Any],
    centrifugo: RecordingCentrifugo,
    clock: FrozenClock,
) -> None:
    url = f"{ROOMS}/{room['id']}"
    key = room_state(room["id"])
    guest = await auth_for(client, "bob")

    async def check_change(response: Response) -> dict[str, Any]:
        assert response.status_code == 200
        assert await app.state.redis.get(key) is None
        state: dict[str, Any] = response.json()
        assert (await client.get(url, headers=host)).json() == state
        assert await app.state.redis.get(key) is not None
        return state

    assert (await client.get(url, headers=host)).status_code == 200
    joined = await check_change(
        await client.post(
            f"{url}/join",
            headers=guest,
            json={"code": room["code"]},
        )
    )
    player = next(item for item in joined["players"] if item["id"] != room["host_id"])
    await check_change(await client.post(f"{url}/ready", headers=guest, json={"ready": True}))
    await check_change(await client.delete(f"{url}/players/{player['id']}", headers=host))
    assert (await client.get(f"{url}/subscription-token", headers=guest)).status_code == 403
    await check_change(await client.post(f"{url}/ready", headers=host, json={"ready": True}))
    await check_change(await client.post(f"{url}/start", headers=host))
    await check_change(await client.post(f"{url}/cancel", headers=host))

    assert [channel for channel, _ in centrifugo.published] == [f"room:{room['id']}"] * 6
    events = [event for _, event in centrifugo.published]
    assert [event["seq"] for event in events] == list(range(1, 7))
    assert [(event["type"], event["data"]) for event in events] == [
        (
            "lobby.player_joined",
            {"user": {"id": player["id"], "display_name": player["display_name"]}},
        ),
        (
            "lobby.ready_changed",
            {
                "user_id": player["id"],
                "is_ready": True,
                "ready_count": 1,
                "total": 2,
            },
        ),
        ("lobby.player_left", {"user_id": player["id"], "reason": "kicked"}),
        (
            "lobby.ready_changed",
            {
                "user_id": room["host_id"],
                "is_ready": True,
                "ready_count": 1,
                "total": 1,
            },
        ),
        ("game.countdown", {"starts_at": (clock.now() + timedelta(seconds=3)).isoformat()}),
        ("game.cancelled", {"reason": "host_cancelled"}),
    ]


async def test_invite_decline_publishes_only_one_notification(
    client: AsyncClient,
    host: dict[str, str],
    room: dict[str, Any],
    centrifugo: RecordingCentrifugo,
) -> None:
    guest = await auth_for(client, "bob")
    guest_id = (await client.get("/api/v1/users/me", headers=guest)).json()["id"]
    url = f"{ROOMS}/{room['id']}/invites"
    for _ in range(2):
        response = await client.post(url, headers=host, json={"user_ids": [guest_id, guest_id]})
        assert response.status_code == 200
    [invite] = (await client.get("/api/v1/invites", headers=guest)).json()
    assert (
        await client.post(f"/api/v1/invites/{invite['id']}/decline", headers=guest)
    ).status_code == 204
    assert (await client.get("/api/v1/invites", headers=guest)).json() == []
    assert (
        await client.post(f"/api/v1/invites/{invite['id']}/accept", headers=guest)
    ).status_code == 403
    [(channel, event)] = centrifugo.published
    assert channel == f"personal:#{guest_id}"
    assert event["type"] == "invite.received"
    assert event["data"] == {key: invite[key] for key in ("room_id", "code", "quiz_title", "host")}


async def test_host_leaves_lobby(
    client: AsyncClient,
    host: dict[str, str],
    room: dict[str, Any],
    centrifugo: RecordingCentrifugo,
) -> None:
    response = await client.post(f"{ROOMS}/{room['id']}/leave", headers=host)
    assert response.json()["status"] == "cancelled"
    assert response.json()["players"] == []
    assert [event["type"] for _, event in centrifugo.published] == [
        "lobby.player_left",
        "game.cancelled",
    ]
    assert centrifugo.published[-1][1]["data"] == {"reason": "host_left"}


async def test_idle_lobby_expires_after_24_hours(
    client: AsyncClient,
    app: FastAPI,
    session: AsyncSession,
    host: dict[str, str],
    room: dict[str, Any],
    clock: FrozenClock,
    centrifugo: RecordingCentrifugo,
) -> None:
    await client.get(f"{ROOMS}/{room['id']}", headers=host)
    key = room_state(room["id"])
    rooms = RoomsService(session, clock, app.state.cache, create_realtime_service(app), 20)
    clock.advance(timedelta(hours=24, seconds=-1))
    assert not await rooms.expire_idle()
    clock.advance(timedelta(seconds=1))
    assert await rooms.expire_idle()
    assert not await rooms.expire_idle()
    assert (await rooms.require_room(UUID(room["id"]))).status == RoomStatus.CANCELLED
    assert await app.state.redis.get(key) is None
    [(_, event)] = centrifugo.published
    assert event["type"] == "game.cancelled"
    assert event["data"] == {"reason": "idle_timeout"}


async def test_concurrent_join_for_last_place(
    client: AsyncClient,
    app: FastAPI,
    app_settings: Settings,
) -> None:
    # Each request needs its own real transaction for the row lock to be exercised.
    app.dependency_overrides.pop(get_session)
    app.state.settings = app_settings.model_copy(update={"room_max_players": 2})
    suffix = uuid4().hex[:8]
    host = await auth_for(client, f"host_{suffix}")
    first = await auth_for(client, f"first_{suffix}")
    second = await auth_for(client, f"second_{suffix}")
    quiz = await create_quiz(client, host)
    question = await create(client, host, single())
    assert (await put_order(client, host, quiz, [question["id"]])).status_code == 200
    room = (await client.post(ROOMS, headers=host, json={"quiz_id": quiz["id"]})).json()
    url = f"{ROOMS}/{room['id']}"
    responses = await asyncio.gather(
        *(
            client.post(f"{url}/join", headers=guest, json={"code": room["code"]})
            for guest in (first, second)
        )
    )
    assert sorted(response.status_code for response in responses) == [200, 409]
    rejected = next(response for response in responses if response.status_code == 409)
    assert rejected.json()["error"]["code"] == "ROOM_FULL"
    assert len((await client.get(url, headers=host)).json()["players"]) == 2
