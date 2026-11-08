"""Rate limiting backed by Redis (docs/cache.md, "Другие задачи Redis").

The limits themselves arrive in TASK-010. For now this only enforces the fail-closed
rule: endpoints guarded by `require_rate_limit_storage` refuse requests while Redis is
unavailable instead of running without a limit.
"""

import structlog
from fastapi import Request
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.errors import AppError

logger = structlog.get_logger(__name__)


async def require_rate_limit_storage(request: Request) -> None:
    redis: Redis = request.app.state.redis
    try:
        await redis.ping()
    except RedisError as exc:
        logger.error("rate_limit.storage_unavailable", path=request.url.path)
        raise AppError(
            "SERVICE_UNAVAILABLE", "Service temporarily unavailable", status_code=503
        ) from exc
