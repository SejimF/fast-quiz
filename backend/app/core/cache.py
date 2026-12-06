"""Cache-aside on Redis (docs/cache.md). PostgreSQL stays the source of truth."""

import asyncio
import secrets
from collections.abc import Awaitable, Callable, Mapping, Sequence

import structlog
from pydantic import BaseModel
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cache_keys, db

logger = structlog.get_logger(__name__)

LOCK_TTL_MS = 3000
LOCK_WAIT_S = 0.2
LOCK_POLL_S = 0.01

# Releases the lock only if it still belongs to the caller.
_RELEASE_LOCK = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""


class Cache:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis
        self._release_script = redis.register_script(_RELEASE_LOCK)

    async def get_or_load[T: BaseModel](
        self, key: str, ttl: int, loader: Callable[[], Awaitable[T]], schema: type[T]
    ) -> T:
        try:
            cached = await self._redis.get(key)
        except RedisError:
            logger.warning("cache.unavailable", key=key, exc_info=True)
            return await loader()

        if cached is not None:
            logger.debug("cache.hit", key=key)
            return schema.model_validate_json(cached)
        logger.debug("cache.miss", key=key)

        lock_key = cache_keys.lock(key)
        token = secrets.token_hex(8)
        try:
            acquired = await self._redis.set(lock_key, token, nx=True, px=LOCK_TTL_MS)
        except RedisError:
            logger.warning("cache.unavailable", key=key, exc_info=True)
            return await loader()

        if acquired:
            try:
                value = await loader()
                try:
                    await self._redis.set(key, value.model_dump_json(), ex=ttl)
                except RedisError:
                    logger.warning("cache.set_failed", key=key, exc_info=True)
                return value
            finally:
                await self._release(lock_key, token)

        waited = await self._wait_for(key, schema)
        if waited is not None:
            return waited
        logger.info("cache.lock_wait_timeout", key=key)
        return await loader()

    async def _wait_for[T: BaseModel](self, key: str, schema: type[T]) -> T | None:
        deadline = asyncio.get_running_loop().time() + LOCK_WAIT_S
        while asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(LOCK_POLL_S)
            try:
                cached = await self._redis.get(key)
            except RedisError:
                return None
            if cached is not None:
                return schema.model_validate_json(cached)
        return None

    async def _release(self, lock_key: str, token: str) -> None:
        try:
            await self._release_script(keys=[lock_key], args=[token])
        except RedisError:
            logger.warning("cache.lock_release_failed", key=lock_key, exc_info=True)

    async def invalidate(self, *keys: str) -> None:
        if not keys:
            return
        try:
            await self._redis.delete(*keys)
        except RedisError:
            logger.warning("cache.invalidate_failed", keys=keys, exc_info=True)

    async def get_many[T: BaseModel](self, keys: Sequence[str], schema: type[T]) -> list[T | None]:
        """MGET; a missing key or an unavailable Redis gives None for that position."""
        if not keys:
            return []
        try:
            raw_values = await self._redis.mget(list(keys))
        except RedisError:
            logger.warning("cache.unavailable", keys=len(keys), exc_info=True)
            return [None] * len(keys)
        return [None if raw is None else schema.model_validate_json(raw) for raw in raw_values]

    async def set_many(self, items: Mapping[str, BaseModel], ttl: int) -> None:
        if not items:
            return
        try:
            async with self._redis.pipeline(transaction=False) as pipe:
                for key, value in items.items():
                    pipe.set(key, value.model_dump_json(), ex=ttl)
                await pipe.execute()
        except RedisError:
            logger.warning("cache.set_many_failed", keys=len(items), exc_info=True)

    async def version(self, version_key: str) -> int | None:
        """Current list version (0 if never bumped); None when Redis is unavailable."""
        try:
            raw = await self._redis.get(version_key)
        except RedisError:
            logger.warning("cache.unavailable", key=version_key, exc_info=True)
            return None
        return int(raw) if raw is not None else 0

    async def bump(self, version_key: str) -> None:
        try:
            await self._redis.incr(version_key)
        except RedisError:
            logger.warning("cache.bump_failed", key=version_key, exc_info=True)


def invalidate_after_commit(session: AsyncSession, cache: Cache, *keys: str) -> None:
    async def hook() -> None:
        await cache.invalidate(*keys)

    db.on_commit(session, hook)


def bump_after_commit(session: AsyncSession, cache: Cache, version_key: str) -> None:
    async def hook() -> None:
        await cache.bump(version_key)

    db.on_commit(session, hook)
