import asyncio
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, make_url, text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession, create_async_engine

from app.core.config import Settings
from app.core.db import get_session
from app.main import create_app, shutdown
from tests.clock import FrozenClock
from tests.fakes import RecordingCentrifugo
from tests.integration.query_counter import QueryCounter

TEST_DB_NAME = "quiz_test"
TEST_REDIS_DB = 15
BACKEND_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def settings() -> Settings:
    base = Settings()
    db_url = make_url(base.database_url).set(database=TEST_DB_NAME)
    redis_url = base.redis_url.rsplit("/", 1)[0] + f"/{TEST_REDIS_DB}"
    return base.model_copy(
        update={
            "database_url": db_url.render_as_string(hide_password=False),
            "redis_url": redis_url,
        }
    )


async def _recreate_database(settings: Settings) -> None:
    admin_url = make_url(settings.database_url).set(database="postgres")
    admin = create_async_engine(admin_url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as conn:
        await conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}" WITH (FORCE)'))
        await conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
    await admin.dispose()


def _upgrade_head(database_url: str) -> None:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["database_url"] = database_url
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head")


@pytest.fixture(scope="session")
async def engine(settings: Settings) -> AsyncIterator[AsyncEngine]:
    await _recreate_database(settings)
    await asyncio.to_thread(_upgrade_head, settings.database_url)
    engine = create_async_engine(settings.database_url)
    yield engine
    await engine.dispose()


@pytest.fixture
async def connection(engine: AsyncEngine) -> AsyncIterator[AsyncConnection]:
    """Each test runs inside an outer transaction that is always rolled back."""
    async with engine.connect() as conn:
        transaction = await conn.begin()
        try:
            yield conn
        finally:
            await transaction.rollback()


@pytest.fixture
async def session(connection: AsyncConnection) -> AsyncIterator[AsyncSession]:
    async with AsyncSession(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    ) as session:
        yield session


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(datetime.now(UTC))


@pytest.fixture
def centrifugo() -> RecordingCentrifugo:
    return RecordingCentrifugo()


@pytest.fixture
def app_settings(settings: Settings) -> Settings:
    """Settings for the app under test; override in a module to change them."""
    return settings


@pytest.fixture
async def app(
    app_settings: Settings,
    session: AsyncSession,
    clock: FrozenClock,
    centrifugo: RecordingCentrifugo,
) -> AsyncIterator[FastAPI]:
    app = create_app(app_settings)
    app.state.clock = clock
    app.state.centrifugo = centrifugo
    await app.state.redis.flushdb()

    async def _session_override() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = _session_override
    yield app
    await shutdown(app)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
        yield client


@pytest.fixture
def queries(engine: AsyncEngine) -> Iterator[QueryCounter]:
    """Counts SQL statements sent through the test engine."""
    counter = QueryCounter()
    event.listen(engine.sync_engine, "before_cursor_execute", counter)
    yield counter
    event.remove(engine.sync_engine, "before_cursor_execute", counter)
