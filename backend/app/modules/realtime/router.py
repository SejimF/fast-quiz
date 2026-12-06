from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import commit, get_session
from app.modules.auth.dependencies import CurrentUser
from app.modules.realtime.service import Realtime, personal_channel

# Mounted only when DEBUG=true (see app.main).
debug_router = APIRouter(prefix="/debug/realtime", tags=["debug"])


@debug_router.post("/ping", status_code=status.HTTP_202_ACCEPTED)
async def ping(
    user: CurrentUser,
    realtime: Realtime,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    """Send a test event to the caller's personal channel."""
    realtime.publish_after_commit(
        session, personal_channel(user.id), "debug.ping", {"user_id": str(user.id)}
    )
    await commit(session)
