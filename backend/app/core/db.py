from collections.abc import AsyncIterator, Awaitable, Callable

import structlog
from fastapi import Request
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, SessionTransaction

logger = structlog.get_logger(__name__)

AfterCommitHook = Callable[[], Awaitable[None]]
_HOOKS_KEY = "after_commit_hooks"


class Base(DeclarativeBase):
    pass


def create_engine(url: str) -> AsyncEngine:
    return create_async_engine(url, pool_pre_ping=True)


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


def on_commit(session: AsyncSession, hook: AfterCommitHook) -> None:
    """Register a side effect (cache invalidation, realtime publish) to run after commit."""
    if not session.in_transaction():
        # Bind the hook to a transaction so that its rollback discards the hook.
        session.sync_session.begin()
    session.info.setdefault(_HOOKS_KEY, []).append(hook)


@event.listens_for(Session, "after_soft_rollback")
def _discard_hooks_on_rollback(session: Session, previous_transaction: SessionTransaction) -> None:
    # Only the outermost session transaction discards hooks; a rolled back
    # begin_nested() savepoint keeps hooks of the enclosing transaction.
    if previous_transaction.parent is None:
        session.info.pop(_HOOKS_KEY, None)


async def commit(session: AsyncSession) -> None:
    """Commit the transaction, then run the hooks registered during it."""
    await session.commit()
    hooks: list[AfterCommitHook] = session.info.pop(_HOOKS_KEY, [])
    for hook in hooks:
        try:
            await hook()
        except Exception:
            logger.exception("after_commit.hook_failed")


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    sessionmaker: async_sessionmaker[AsyncSession] = request.app.state.sessionmaker
    async with sessionmaker() as session:
        yield session
