import asyncio

import structlog
from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError

from app.modules.game.service import GameService
from app.modules.realtime.service import create_realtime_service
from app.modules.rooms.service import RoomsService

logger = structlog.get_logger(__name__)


async def run_round_timer(app: FastAPI) -> None:
    state = app.state
    while True:
        try:
            async with state.sessionmaker() as session:
                game = GameService(
                    RoomsService(
                        session,
                        state.clock,
                        state.cache,
                        create_realtime_service(app),
                        state.settings.room_max_players,
                    )
                )
                for _ in range(100):
                    if not await game.tick():
                        break
        except SQLAlchemyError:
            logger.exception("rounds.timer_failed")
        await asyncio.sleep(0.25)
