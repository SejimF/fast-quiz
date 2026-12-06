import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

import httpx
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from app.core import health
from app.core.cache import Cache
from app.core.clock import SystemClock
from app.core.config import Settings, get_settings
from app.core.db import create_engine, create_sessionmaker
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.modules.auth import router as auth_router
from app.modules.catalog import router as catalog_router
from app.modules.library import router as library_router
from app.modules.questions import router as questions_router
from app.modules.quizzes import router as quizzes_router
from app.modules.realtime import router as realtime_router
from app.modules.realtime.client import HttpCentrifugoClient
from app.modules.realtime.events import InMemorySeqSource
from app.modules.rooms import router as rooms_router
from app.modules.rooms.worker import expire_idle_lobbies
from app.modules.users import router as users_router
from app.workers.round_timer import run_round_timer

API_PREFIX = "/api/v1"


async def shutdown(app: FastAPI) -> None:
    await app.state.http.aclose()
    await app.state.redis.aclose()
    await app.state.engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        workers = [asyncio.create_task(run(app)) for run in (expire_idle_lobbies, run_round_timer)]
        try:
            yield
        finally:
            for worker in workers:
                worker.cancel()
            with suppress(asyncio.CancelledError):
                await asyncio.gather(*workers)
            await shutdown(app)

    app = FastAPI(title="Quiz API", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = create_engine(settings.database_url)
    app.state.sessionmaker = create_sessionmaker(app.state.engine)
    app.state.redis = Redis.from_url(settings.redis_url, socket_timeout=1.0)
    app.state.cache = Cache(app.state.redis)
    app.state.clock = SystemClock()
    app.state.http = httpx.AsyncClient(timeout=2.0)
    app.state.centrifugo = HttpCentrifugoClient(
        api_url=settings.centrifugo_api_url,
        api_key=settings.centrifugo_api_key,
        http=app.state.http,
    )
    app.state.realtime_seq = InMemorySeqSource()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_error_handlers(app)
    app.include_router(health.router)

    api = APIRouter(prefix=API_PREFIX)
    api.include_router(auth_router.router)
    api.include_router(users_router.router)
    api.include_router(catalog_router.router)
    api.include_router(questions_router.router)
    api.include_router(quizzes_router.router)
    api.include_router(library_router.router)
    api.include_router(rooms_router.router)
    api.include_router(rooms_router.invites_router)
    if settings.debug:
        api.include_router(realtime_router.debug_router)
    app.include_router(api)
    return app
