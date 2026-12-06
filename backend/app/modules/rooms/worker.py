import asyncio

import structlog
from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError

from app.modules.realtime.service import create_realtime_service
from app.modules.rooms.service import RoomsService

logger = structlog.get_logger(__name__)


async def expire_idle_lobbies(app: FastAPI) -> None:
    state = app.state
    while True:
        try:
            async with state.sessionmaker() as session:
                rooms = RoomsService(
                    session,
                    state.clock,
                    state.cache,
                    create_realtime_service(app),
                    state.settings.room_max_players,
                )
                for _ in range(100):
                    if not await rooms.expire_idle():
                        break
        except SQLAlchemyError:
            logger.exception("rooms.expire_idle_failed")
        await asyncio.sleep(60)
