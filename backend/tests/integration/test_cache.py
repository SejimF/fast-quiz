import asyncio
from collections.abc import AsyncIterator
from typing import Any

import pytest
from pydantic import BaseModel
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cache_keys, db
from app.core.cache import Cache, bump_after_commit, invalidate_after_commit
from app.core.config import Settings

KEY = "test:item"


class Item(BaseModel):
    id: int
    title: str


class CountingLoader:
    def __init__(self, delay_s: float = 0.0) -> None:
        self.calls = 0
        self.delay_s = delay_s

    async def __call__(self) -> Item:
        self.calls += 1
        if self.delay_s:
            await asyncio.sleep(self.delay_s)  # simulates a slow database read
        return Item(id=1, title="from-db")


class FailingRedis(Redis):
    """Redis client whose every command fails, as if the server were down."""

    async def execute_command(self, *args: Any, **options: Any) -> Any:
        raise RedisConnectionError("redis is down")


@pytest.fixture
async def redis(settings: Settings) -> AsyncIterator[Redis]:
    client = Redis.from_url(settings.redis_url)
    await client.flushdb()
    yield client
    await client.aclose()


@pytest.fixture
def cache(redis: Redis) -> Cache:
    return Cache(redis)


async def test_miss_calls_loader_once_and_stores_value_with_ttl(cache: Cache, redis: Redis) -> None:
    loader = CountingLoader()

    result = await cache.get_or_load(KEY, 60, loader, Item)

    assert result == Item(id=1, title="from-db")
    assert loader.calls == 1
    stored = await redis.get(KEY)
    assert stored is not None
    assert Item.model_validate_json(stored) == result
    assert 0 < await redis.ttl(KEY) <= 60


async def test_hit_does_not_call_loader(cache: Cache, redis: Redis) -> None:
    await redis.set(KEY, Item(id=2, title="cached").model_dump_json(), ex=60)
    loader = CountingLoader()

    result = await cache.get_or_load(KEY, 60, loader, Item)

    assert result == Item(id=2, title="cached")
    assert loader.calls == 0


async def test_concurrent_misses_call_loader_once(cache: Cache) -> None:
    loader = CountingLoader(delay_s=0.05)

    results = await asyncio.gather(*(cache.get_or_load(KEY, 60, loader, Item) for _ in range(20)))

    assert loader.calls == 1
    assert all(r == Item(id=1, title="from-db") for r in results)


async def test_failing_redis_returns_loader_result(settings: Settings) -> None:
    cache = Cache(FailingRedis.from_url(settings.redis_url))
    loader = CountingLoader()

    result = await cache.get_or_load(KEY, 60, loader, Item)

    assert result == Item(id=1, title="from-db")
    assert loader.calls == 1


async def test_failing_redis_does_not_break_invalidate(settings: Settings) -> None:
    cache = Cache(FailingRedis.from_url(settings.redis_url))

    await cache.invalidate(KEY)
    await cache.bump(cache_keys.library_version())


async def test_invalidate_runs_after_commit(
    cache: Cache, redis: Redis, session: AsyncSession
) -> None:
    await redis.set(KEY, "stale", ex=60)

    invalidate_after_commit(session, cache, KEY)
    assert await redis.get(KEY) == b"stale"  # nothing happens before commit

    await db.commit(session)

    assert await redis.get(KEY) is None


async def test_invalidate_skipped_on_rollback(
    cache: Cache, redis: Redis, session: AsyncSession
) -> None:
    await redis.set(KEY, "kept", ex=60)

    invalidate_after_commit(session, cache, KEY)
    await session.rollback()
    await db.commit(session)  # a later commit must not run the discarded hook

    assert await redis.get(KEY) == b"kept"


async def test_bump_increments_version_after_commit(
    cache: Cache, redis: Redis, session: AsyncSession
) -> None:
    version_key = cache_keys.library_version()

    bump_after_commit(session, cache, version_key)
    bump_after_commit(session, cache, version_key)
    await db.commit(session)

    assert await redis.get(version_key) == b"2"
