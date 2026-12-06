"""Event envelope `{type, seq, server_time, data}` and sequence numbers."""

from collections import defaultdict
from datetime import datetime
from typing import Any, Protocol


class SeqSource(Protocol):
    async def next(self, channel: str) -> int: ...


class InMemorySeqSource:
    """Per-channel counter in process memory.

    Temporary: rooms (TASK-007) switch to a persisted counter, see docs/decisions.md.
    """

    def __init__(self) -> None:
        self._counters: defaultdict[str, int] = defaultdict(int)

    async def next(self, channel: str) -> int:
        self._counters[channel] += 1
        return self._counters[channel]


def build_envelope(type_: str, data: dict[str, Any], *, seq: int, now: datetime) -> dict[str, Any]:
    return {"type": type_, "seq": seq, "server_time": now.isoformat(), "data": data}
