from collections.abc import Awaitable, Callable
from typing import Annotated

import httpx
import structlog
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.db import get_session

router = APIRouter(tags=["health"])
logger = structlog.get_logger(__name__)

Check = Callable[[], Awaitable[bool]]
CHECK_TIMEOUT_S = 2.0


def database_check(session: Annotated[AsyncSession, Depends(get_session)]) -> Check:
    async def check() -> bool:
        try:
            await session.execute(text("SELECT 1"))
        except Exception:
            logger.warning("readyz.database_unavailable", exc_info=True)
            return False
        return True

    return check


def centrifugo_check(request: Request) -> Check:
    settings: Settings = request.app.state.settings

    async def check() -> bool:
        try:
            async with httpx.AsyncClient(timeout=CHECK_TIMEOUT_S) as client:
                response = await client.post(
                    f"{settings.centrifugo_api_url}/info",
                    headers={"X-API-Key": settings.centrifugo_api_key},
                    json={},
                )
            response.raise_for_status()
        except httpx.HTTPError:
            logger.warning("readyz.centrifugo_unavailable", exc_info=True)
            return False
        return True

    return check


def redis_check(request: Request) -> Check:
    redis: Redis = request.app.state.redis

    async def check() -> bool:
        try:
            await redis.ping()
        except Exception:
            logger.warning("readyz.redis_unavailable", exc_info=True)
            return False
        return True

    return check


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(
    db: Annotated[Check, Depends(database_check)],
    centrifugo: Annotated[Check, Depends(centrifugo_check)],
    redis: Annotated[Check, Depends(redis_check)],
) -> JSONResponse:
    results = {"database": await db(), "centrifugo": await centrifugo(), "redis": await redis()}
    checks = {name: "ok" if ok else "unavailable" for name, ok in results.items()}

    if not (results["database"] and results["centrifugo"]):
        status_code, status = 503, "unavailable"
    elif not results["redis"]:
        status_code, status = 200, "degraded"
    else:
        status_code, status = 200, "ok"

    return JSONResponse(status_code=status_code, content={"status": status, "checks": checks})
