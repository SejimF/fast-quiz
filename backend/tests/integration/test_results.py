from datetime import timedelta
from uuid import UUID, uuid4

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache_keys import room_results
from app.modules.rooms.models import Room, RoomPlayer
from app.modules.rooms.status import RoomStatus
from tests.clock import FrozenClock
from tests.integration.query_counter import QueryCounter
from tests.integration.questions_helpers import auth_for
from tests.integration.test_game import correct_options, engine, prepare

HISTORY = "/api/v1/rooms/history"


async def test_results_access_and_warm_cache(
    client: AsyncClient,
    app: FastAPI,
    session: AsyncSession,
    clock: FrozenClock,
    queries: QueryCounter,
) -> None:
    url, host, _, _ = await prepare(client, guest=False)
    outsider = await auth_for(client, f"out_{uuid4().hex[:8]}")
    results_url = f"{url}/results"
    denied = await client.get(results_url, headers=outsider)
    assert denied.status_code == 403
    pending = await client.get(results_url, headers=host)
    assert pending.status_code == 409
    assert pending.json()["error"]["code"] == "ROOM_NOT_FINISHED"

    clock.advance(timedelta(seconds=3))
    service = engine(app, session)
    assert await service.tick()
    clock.advance(timedelta(seconds=21))
    assert await service.tick()
    response = await client.get(results_url, headers=host)
    assert response.status_code == 200
    finished = response.json()
    assert await app.state.redis.get(room_results(finished["room"]["id"])) is not None
    [entry] = finished["leaderboard"]
    assert entry["rank"] == 1 and entry["score"] == 0
    assert entry["no_answer"] == 1 and entry["avg_time_ms"] is None
    [round_] = finished["rounds"]
    assert round_["stats"] == {"correct_ratio": 0.0, "avg_time_ms": None}
    [answer] = round_["answers"]
    assert answer == {
        "user_id": entry["user"]["id"],
        "status": "no_answer",
        "value": None,
        "time_ms": None,
        "score": 0,
    }
    assert finished["series"]["cumulative_score"] == [
        {"user_id": entry["user"]["id"], "points": [0]}
    ]
    count = queries.count
    assert (await client.get(results_url, headers=host)).json() == finished
    assert (await client.get(results_url, headers=outsider)).status_code == 403
    assert queries.count == count


async def test_results_match_answers_and_keep_players_who_leave(
    client: AsyncClient,
    app: FastAPI,
    session: AsyncSession,
    clock: FrozenClock,
) -> None:
    url, host, guest, questions = await prepare(client, three=True)
    service = engine(app, session)
    host_id = (await client.get("/api/v1/users/me", headers=host)).json()["id"]
    guest_id = (await client.get("/api/v1/users/me", headers=guest)).json()["id"]
    clock.advance(timedelta(seconds=3))
    assert await service.tick()
    clock.advance(timedelta(seconds=4))
    correct = correct_options(questions[0])
    wrong = [option["id"] for option in questions[0]["options"] if not option["is_correct"]]
    response = await client.post(
        f"{url}/rounds/0/answer", headers=host, json={"option_ids": correct}
    )
    assert response.is_success
    clock.advance(timedelta(seconds=2))
    response = await client.post(
        f"{url}/rounds/0/answer", headers=guest, json={"option_ids": wrong}
    )
    assert response.is_success

    clock.advance(timedelta(seconds=5))
    assert await service.tick()
    response = await client.post(
        f"{url}/rounds/1/answer",
        headers=host,
        json={"option_ids": correct_options(questions[1])[:1]},
    )
    assert response.is_success
    response = await client.post(
        f"{url}/rounds/1/answer",
        headers=guest,
        json={"option_ids": correct_options(questions[1])},
    )
    assert response.is_success
    assert (await client.post(f"{url}/leave", headers=guest)).is_success
    clock.advance(timedelta(seconds=5))
    assert await service.tick()
    clock.advance(timedelta(seconds=21))
    assert await service.tick()
    edit = await client.patch(
        f"/api/v1/questions/{questions[0]['id']}",
        headers=host,
        json={"text": "Новое название"},
    )
    assert edit.is_success

    response = await client.get(f"{url}/results", headers=guest)
    assert response.is_success
    result = response.json()
    assert result == (await client.get(f"{url}/results", headers=host)).json()
    first, second, third = result["rounds"]
    assert first["question"]["text"] == questions[0]["text"]
    assert first["question"]["correct"] == correct
    assert first["stats"] == {"correct_ratio": 0.5, "avg_time_ms": 5000}
    assert [entry["status"] for entry in first["answers"]] == ["correct", "wrong"]
    assert [entry["status"] for entry in second["answers"]] == ["partial", "correct"]
    assert [entry["status"] for entry in third["answers"]] == ["no_answer", "no_answer"]
    assert result["series"]["cumulative_score"] == [
        {"user_id": host_id, "points": [900, 1400, 1400]},
        {"user_id": guest_id, "points": [0, 1000, 1000]},
    ]
    first_player, second_player = result["leaderboard"]
    assert {
        key: first_player[key] for key in ("rank", "score", "correct", "partial", "no_answer")
    } == {
        "rank": 1,
        "score": 1400,
        "correct": 1,
        "partial": 1,
        "no_answer": 1,
    }
    assert second_player["user"]["id"] == guest_id
    assert second_player["rank"] == 2 and second_player["wrong"] == 1
    assert second_player["avg_time_ms"] == 3000 and second_player["score"] == 1000

    history = (await client.get(HISTORY, headers=guest)).json()
    assert [item["id"] for item in history] == [result["room"]["id"]]
    assert history[0]["rank"] == 2


async def test_history_contains_only_own_finished_games_in_reverse_order(
    client: AsyncClient,
    app: FastAPI,
    session: AsyncSession,
    clock: FrozenClock,
) -> None:
    url, host, _, _ = await prepare(client, guest=False)
    outsider = await auth_for(client, f"out_{uuid4().hex[:8]}")
    outsider_id = UUID((await client.get("/api/v1/users/me", headers=outsider)).json()["id"])
    clock.advance(timedelta(seconds=3))
    service = engine(app, session)
    assert await service.tick()
    clock.advance(timedelta(seconds=21))
    assert await service.tick()
    room = await session.get(Room, UUID(url.rsplit("/", 1)[-1]))
    assert room is not None and room.finished_at is not None
    for participant, status, code, offset in (
        (room.host_id, RoomStatus.FINISHED, "NEW222", 60),
        (outsider_id, RoomStatus.FINISHED, "OTHER2", 120),
        (room.host_id, RoomStatus.CANCELLED, "CANCEL", 180),
    ):
        fixture = Room(
            quiz_id=room.quiz_id,
            host_id=participant,
            code=code,
            status=status,
            settings=room.settings,
            last_activity_at=clock.now(),
            started_at=clock.now(),
            finished_at=room.finished_at + timedelta(seconds=offset),
        )
        session.add(fixture)
        await session.flush()
        session.add(
            RoomPlayer(room_id=fixture.id, user_id=participant, final_rank=1, final_score=10)
        )
        await session.flush()

    response = await client.get(HISTORY, headers=host)
    assert response.is_success
    newest, oldest = response.json()
    assert oldest["id"] == str(room.id)
    assert newest["score"] == 10
    assert newest["finished_at"] > oldest["finished_at"]
    [other] = (await client.get(HISTORY, headers=outsider)).json()
    assert other["id"] not in {newest["id"], oldest["id"]}
