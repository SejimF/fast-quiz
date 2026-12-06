from typing import Any

from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError


class FailingRedis(Redis):
    """Redis client whose every command fails, as if the server were down."""

    async def execute_command(self, *args: Any, **options: Any) -> Any:
        raise RedisConnectionError("redis is down")


class RecordingCentrifugo:
    """Stand-in for the Centrifugo server API that records calls instead of sending them."""

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.online: set[str] | None = None
        self.published: list[tuple[str, Any]] = []
        self.broadcasts: list[tuple[list[str], Any]] = []
        self.disconnected: list[str] = []

    def _check(self) -> None:
        if self.fail:
            from app.modules.realtime.client import CentrifugoError

            raise CentrifugoError("centrifugo is down")

    async def publish(self, channel: str, data: Any) -> None:
        self._check()
        self.published.append((channel, data))

    async def broadcast(self, channels: list[str], data: Any) -> None:
        self._check()
        self.broadcasts.append((channels, data))

    async def disconnect(self, user: str) -> None:
        self._check()
        self.disconnected.append(user)

    async def presence(self, channel: str) -> set[str] | None:
        self._check()
        return self.online
