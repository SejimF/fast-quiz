import asyncio
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache_keys import room_state, round_check
from app.core.db import get_session
from app.modules.game.service import GRACE, REVIEW_TIME, GameService
from app.modules.realtime.service import create_realtime_service
from app.modules.rooms.service import RoomsService
from tests.clock import FrozenClock
from tests.fakes import RecordingCentrifugo
from tests.integration.questions_helpers import auth_for, create, multiple, single, text_question
from tests.integration.quizzes_helpers import create_quiz, put_order

ROOMS = "/api/v1/rooms"


def engine(app: FastAPI, session: AsyncSession) -> GameService:
    return GameService(
        RoomsService(
            session,
            app.state.clock,
            app.state.cache,
            create_realtime_service(app),
            50,
        )
    )


async def prepare(
    client: AsyncClient,
    *,
    three: bool = False,
    guest: bool = True,
) -> tuple[str, dict[str, str], dict[str, str], list[dict[str, Any]]]:
    suffix = uuid4().hex[:8]
    host_headers = await auth_for(client, f"host_{suffix}")
    guest_headers = await auth_for(client, f"guest_{suffix}") if guest else {}
    quiz = await create_quiz(client, host_headers, default_time_limit_sec=20, shuffle_options=False)
    payloads = [single(points=1000, explanation="Столица")]
    if three:
        payloads.extend([multiple(), text_question(text_answers=["Москва"])])
    questions = [await create(client, host_headers, payload) for payload in payloads]
    response = await put_order(
        client, host_headers, quiz, [question["id"] for question in questions]
    )
    assert response.status_code == 200
    response = await client.post(ROOMS, headers=host_headers, json={"quiz_id": quiz["id"]})
    assert response.status_code == 201
    room = response.json()
    url = f"{ROOMS}/{room['id']}"
    if guest:
        response = await client.post(
            f"{url}/join", headers=guest_headers, json={"code": room["code"]}
        )
        assert response.status_code == 200
        assert (
            await client.post(f"{url}/ready", headers=guest_headers, json={"ready": True})
        ).is_success
    assert (
        await client.post(f"{url}/ready", headers=host_headers, json={"ready": True})
    ).is_success
    assert (await client.post(f"{url}/start", headers=host_headers)).is_success
    return url, host_headers, guest_headers, questions


def correct_options(question: dict[str, Any]) -> list[str]:
    return [option["id"] for option in question["options"] if option["is_correct"]]


def assert_public(value: object) -> None:
    if isinstance(value, dict):
        assert (
            not {"correct", "is_correct", "explanation", "text_answers", "question_plan"}
            & value.keys()
        )
        for item in value.values():
            assert_public(item)
    elif isinstance(value, list):
        for item in value:
            assert_public(item)


async def test_three_round_game_redaction_cache_recovery_and_soft_delete(
    client: AsyncClient,
    app: FastAPI,
    session: AsyncSession,
    clock: FrozenClock,
    centrifugo: RecordingCentrifugo,
) -> None:
    url, host, guest, questions = await prepare(client, three=True)
    service = engine(app, session)
    clock.advance(timedelta(seconds=3))
    assert await service.tick()
    room_id = UUID(url.rsplit("/", 1)[-1])

    first = (await client.get(url, headers=host)).json()
    assert first["current_round"]["index"] == 0
    assert_public(first)
    round_ = await service.repo.round(room_id, 0)
    assert round_ is not None
    old_snapshot = dict(round_.question_snapshot)
    clock.advance(timedelta(seconds=4))
    first_answer = await client.post(
        f"{url}/rounds/0/answer",
        headers=host,
        json={"option_ids": correct_options(questions[0])},
    )
    assert first_answer.json() == {"round_index": 0, "response_time_ms": 4000}
    assert (await client.get(url, headers=host)).json()["my_answer"] == first_answer.json()
    assert "my_answer" not in (await client.get(url, headers=guest)).json()
    assert await app.state.redis.get(round_check(round_.id)) is not None
    cached = await app.state.redis.get(room_state(room_id))
    assert cached is not None
    assert b"my_answer" not in cached
    for _, event in centrifugo.published:
        assert_public(event)

    # These are the only Redis keys used for game state. Flush the test DB only.
    await app.state.redis.flushdb()
    clock.advance(timedelta(seconds=2))
    answer = await client.post(
        f"{url}/rounds/0/answer",
        headers=guest,
        json={"option_ids": correct_options(questions[0])},
    )
    assert answer.is_success
    closed = (await client.get(url, headers=host)).json()
    assert closed["current_round"]["review"]["correct"] == correct_options(questions[0])
    assert closed["my_result"]["score"] == 900

    clock.advance(REVIEW_TIME)
    assert await engine(app, session).tick()
    assert (await client.get(url, headers=host)).json()["current_round"]["index"] == 1
    options = correct_options(questions[1])
    response = await client.post(
        f"{url}/rounds/1/answer", headers=host, json={"option_ids": options[:1]}
    )
    assert response.is_success
    response = await client.post(
        f"{url}/rounds/1/answer", headers=guest, json={"option_ids": options}
    )
    assert response.is_success
    clock.advance(REVIEW_TIME)
    assert await service.tick()
    for headers in (host, guest):
        response = await client.post(
            f"{url}/rounds/2/answer", headers=headers, json={"text": "«Москва»"}
        )
        assert response.is_success

    final = (await client.get(url, headers=host)).json()
    assert final["status"] == "finished"
    players = sorted(await service.repo.players(room_id), key=lambda player: player.final_rank or 0)
    assert [player.final_rank for player in players] == [1, 2]
    assert [player.final_score for player in players] == [2850, 2400]
    types = [event["type"] for _, event in centrifugo.published]
    assert types.count("round.started") == types.count("round.ended") == 3
    assert types.count("game.finished") == 1

    assert await app.state.redis.get(round_check(round_.id)) is None
    question_url = f"/api/v1/questions/{questions[0]['id']}"
    assert (
        await client.patch(question_url, headers=host, json={"text": "Изменённый вопрос"})
    ).is_success
    assert (await client.delete(question_url, headers=host)).is_success
    assert (await client.get(question_url, headers=host)).status_code == 404
    saved = await service.repo.round(room_id, 0)
    assert saved is not None and saved.question_snapshot == old_snapshot


async def test_deadline_grace_and_restart(
    client: AsyncClient,
    app: FastAPI,
    session: AsyncSession,
    clock: FrozenClock,
    centrifugo: RecordingCentrifugo,
) -> None:
    url, host, guest, questions = await prepare(client)
    clock.advance(timedelta(seconds=3))
    assert await engine(app, session).tick()
    clock.advance(timedelta(seconds=20) + GRACE)
    payload = {"option_ids": correct_options(questions[0])}
    accepted = await client.post(f"{url}/rounds/0/answer", headers=host, json=payload)
    assert accepted.json()["response_time_ms"] == 20300
    clock.advance(timedelta(milliseconds=1))
    late = await client.post(f"{url}/rounds/0/answer", headers=guest, json=payload)
    assert late.json()["error"]["code"] == "ROUND_CLOSED"
    restarted = engine(app, session)
    assert await restarted.tick()
    assert not await restarted.tick()
    assert (await client.get(url, headers=host)).json()["status"] == "finished"
    assert sum(event["type"] == "round.ended" for _, event in centrifugo.published) == 1


async def test_answer_and_worker_concurrency(
    client: AsyncClient,
    app: FastAPI,
    clock: FrozenClock,
    centrifugo: RecordingCentrifugo,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app.dependency_overrides.pop(get_session)
    url, host, _, questions = await prepare(client, guest=False)
    clock.advance(timedelta(seconds=3))
    async with app.state.sessionmaker() as session:
        assert await engine(app, session).tick()
    payload = {"option_ids": correct_options(questions[0])}
    clock.advance(timedelta(seconds=20) + GRACE)

    async def worker() -> bool:
        async with app.state.sessionmaker() as session:
            return await engine(app, session).tick()

    entered_presence = asyncio.Event()
    release_answer = asyncio.Event()

    async def blocked_presence(channel: str) -> set[str] | None:
        entered_presence.set()
        await release_answer.wait()
        return None

    monkeypatch.setattr(centrifugo, "presence", blocked_presence)
    answering = asyncio.create_task(
        client.post(f"{url}/rounds/0/answer", headers=host, json=payload)
    )
    try:
        await asyncio.wait_for(entered_presence.wait(), timeout=5)
        clock.advance(timedelta(milliseconds=1))
        assert not await worker()
        repeating = asyncio.create_task(
            client.post(f"{url}/rounds/0/answer", headers=host, json=payload)
        )
    finally:
        release_answer.set()
    first, second = await asyncio.gather(answering, repeating)
    assert sorted([first.status_code, second.status_code]) == [200, 409]
    duplicate = first if first.status_code == 409 else second
    assert duplicate.json()["error"]["code"] == "ALREADY_ANSWERED"
    clock.advance(timedelta(seconds=1))
    assert not await worker()
    assert sum(event["type"] == "round.ended" for _, event in centrifugo.published) == 1


async def test_offline_guest_does_not_block_round(
    client: AsyncClient,
    app: FastAPI,
    session: AsyncSession,
    clock: FrozenClock,
    centrifugo: RecordingCentrifugo,
) -> None:
    url, host, guest, questions = await prepare(client)
    host_id = (await client.get("/api/v1/users/me", headers=host)).json()["id"]
    guest_id = (await client.get("/api/v1/users/me", headers=guest)).json()["id"]
    centrifugo.online = {host_id, guest_id}
    clock.advance(timedelta(seconds=3))
    service = engine(app, session)
    assert await service.tick()
    response = await client.post(
        f"{url}/rounds/0/answer",
        headers=host,
        json={"option_ids": correct_options(questions[0])},
    )
    assert response.is_success
    assert (await client.get(url, headers=host)).json()["status"] == "in_progress"

    centrifugo.online = {host_id}
    clock.advance(timedelta(seconds=1))
    assert await service.tick()
    assert (await client.get(url, headers=guest)).json()["status"] == "finished"
    players = await service.repo.players(UUID(url.rsplit("/", 1)[-1]))
    assert sorted((player.final_score or 0) for player in players) == [0, 1000]


async def test_host_can_leave_running_game_and_last_player_cancels(
    client: AsyncClient,
    app: FastAPI,
    session: AsyncSession,
    clock: FrozenClock,
) -> None:
    url, host, guest, _ = await prepare(client)
    clock.advance(timedelta(seconds=3))
    assert await engine(app, session).tick()
    assert (await client.post(f"{url}/leave", headers=host)).json()["status"] == "in_progress"
    assert (await client.post(f"{url}/leave", headers=guest)).json()["status"] == "cancelled"
