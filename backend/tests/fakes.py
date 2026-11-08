from typing import Any

from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError


class FailingRedis(Redis):
    """Redis client whose every command fails, as if the server were down."""

    async def execute_command(self, *args: Any, **options: Any) -> Any:
        raise RedisConnectionError("redis is down")
