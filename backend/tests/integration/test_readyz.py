from fastapi import FastAPI
from httpx import AsyncClient

from app.core import health


async def _unavailable() -> bool:
    return False


async def test_readyz_ok_when_all_dependencies_available(client: AsyncClient) -> None:
    response = await client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "checks": {"database": "ok", "centrifugo": "ok", "redis": "ok"},
    }


async def test_readyz_503_when_database_unavailable(app: FastAPI, client: AsyncClient) -> None:
    app.dependency_overrides[health.database_check] = lambda: _unavailable

    response = await client.get("/readyz")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["checks"]["database"] == "unavailable"
    assert body["checks"]["centrifugo"] == "ok"


async def test_readyz_503_when_centrifugo_unavailable(app: FastAPI, client: AsyncClient) -> None:
    app.dependency_overrides[health.centrifugo_check] = lambda: _unavailable

    response = await client.get("/readyz")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["checks"]["centrifugo"] == "unavailable"
    assert body["checks"]["database"] == "ok"


async def test_readyz_degraded_when_redis_unavailable(app: FastAPI, client: AsyncClient) -> None:
    app.dependency_overrides[health.redis_check] = lambda: _unavailable

    response = await client.get("/readyz")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"]["redis"] == "unavailable"
