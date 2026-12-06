from sqlalchemy.ext.asyncio import AsyncSession
from structlog.testing import capture_logs

from app.core.db import commit
from app.modules.realtime.events import InMemorySeqSource
from app.modules.realtime.service import RealtimeService
from tests.clock import FrozenClock
from tests.fakes import RecordingCentrifugo


def _service(centrifugo: RecordingCentrifugo, clock: FrozenClock) -> RealtimeService:
    return RealtimeService(client=centrifugo, seq=InMemorySeqSource(), clock=clock)


async def test_event_published_only_after_commit(session: AsyncSession, clock: FrozenClock) -> None:
    centrifugo = RecordingCentrifugo()
    realtime = _service(centrifugo, clock)

    realtime.publish_after_commit(session, "personal:#1", "debug.ping", {"x": 1})
    assert centrifugo.published == []

    await commit(session)

    assert centrifugo.published == [
        (
            "personal:#1",
            {
                "type": "debug.ping",
                "seq": 1,
                "server_time": clock.now().isoformat(),
                "data": {"x": 1},
            },
        )
    ]


async def test_event_not_published_after_rollback(
    session: AsyncSession, clock: FrozenClock
) -> None:
    centrifugo = RecordingCentrifugo()
    realtime = _service(centrifugo, clock)

    realtime.publish_after_commit(session, "personal:#1", "debug.ping", {})
    await session.rollback()
    await commit(session)

    assert centrifugo.published == []


async def test_publish_failure_is_logged_and_does_not_raise(
    session: AsyncSession, clock: FrozenClock
) -> None:
    realtime = _service(RecordingCentrifugo(fail=True), clock)

    realtime.publish_after_commit(session, "personal:#1", "debug.ping", {})
    with capture_logs() as logs:
        await commit(session)

    failures = [e for e in logs if e["event"] == "realtime.publish_failed"]
    assert failures and failures[0]["channel"] == "personal:#1"
