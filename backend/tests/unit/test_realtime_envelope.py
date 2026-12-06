from datetime import UTC, datetime

from app.modules.realtime.events import InMemorySeqSource, build_envelope


def test_envelope_shape() -> None:
    now = datetime(2026, 1, 1, 12, 0, 0, 123000, tzinfo=UTC)

    envelope = build_envelope("debug.ping", {"a": 1}, seq=7, now=now)

    assert envelope == {
        "type": "debug.ping",
        "seq": 7,
        "server_time": "2026-01-01T12:00:00.123000+00:00",
        "data": {"a": 1},
    }


async def test_seq_grows_monotonically_per_channel() -> None:
    seq = InMemorySeqSource()

    first = [await seq.next("personal:#1") for _ in range(3)]
    other = await seq.next("personal:#2")

    assert first == [1, 2, 3]
    assert other == 1
