from fastapi import APIRouter, FastAPI
from httpx import AsyncClient
from pydantic import BaseModel, Field

from app.core.errors import AppError

probe = APIRouter(prefix="/__probe")


class Payload(BaseModel):
    name: str = Field(min_length=3)
    age: int


@probe.post("/validate")
async def validate(payload: Payload) -> dict[str, str]:
    return {"name": payload.name}


@probe.get("/app-error")
async def app_error() -> None:
    raise AppError("ROOM_FULL", "Room is full", status_code=409, details={"limit": 50})


async def test_validation_error_has_unified_format(app: FastAPI, client: AsyncClient) -> None:
    app.include_router(probe)

    response = await client.post("/__probe/validate", json={"name": "ab"})

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert isinstance(error["message"], str)
    assert set(error["details"]["fields"]) == {"name", "age"}


async def test_unknown_route_is_not_found(client: AsyncClient) -> None:
    response = await client.get("/no-such-route")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "NOT_FOUND", "message": "Not Found", "details": {}}
    }


async def test_app_error_is_rendered_with_its_code(app: FastAPI, client: AsyncClient) -> None:
    app.include_router(probe)

    response = await client.get("/__probe/app-error")

    assert response.status_code == 409
    assert response.json() == {
        "error": {"code": "ROOM_FULL", "message": "Room is full", "details": {"limit": 50}}
    }


class Nested(BaseModel):
    tags: list[str] = Field(default_factory=list)
    options: list[Payload] = Field(default_factory=list)


@probe.post("/nested")
async def nested(payload: Nested) -> dict[str, int]:
    return {"tags": len(payload.tags)}


async def test_nested_errors_are_reported_under_the_top_level_field(
    app: FastAPI, client: AsyncClient
) -> None:
    app.include_router(probe)

    response = await client.post(
        "/__probe/nested", json={"tags": [1], "options": [{"name": "abc", "age": 1}, {"name": "x"}]}
    )

    assert response.status_code == 422
    assert set(response.json()["error"]["details"]["fields"]) == {"tags", "options"}
