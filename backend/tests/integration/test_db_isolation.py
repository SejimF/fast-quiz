from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession


@pytest.fixture(scope="module")
async def probe_table(engine: AsyncEngine) -> AsyncIterator[None]:
    async with engine.begin() as conn:
        await conn.execute(text("CREATE TABLE isolation_probe (marker text NOT NULL)"))
    yield
    async with engine.begin() as conn:
        await conn.execute(text("DROP TABLE isolation_probe"))


async def _write_and_read(session: AsyncSession, marker: str) -> list[str]:
    await session.execute(text("INSERT INTO isolation_probe VALUES (:m)"), {"m": marker})
    await session.commit()
    rows = await session.execute(text("SELECT marker FROM isolation_probe"))
    return [row.marker for row in rows]


@pytest.mark.usefixtures("probe_table")
async def test_first_writer_sees_only_own_data(session: AsyncSession) -> None:
    assert await _write_and_read(session, "first") == ["first"]


@pytest.mark.usefixtures("probe_table")
async def test_second_writer_sees_only_own_data(session: AsyncSession) -> None:
    assert await _write_and_read(session, "second") == ["second"]
