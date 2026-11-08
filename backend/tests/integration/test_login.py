import pytest
from httpx import AsyncClient

from tests.integration.auth_helpers import (
    LOGIN_URL,
    PASSWORD,
    refresh_cookie_header,
    register,
)

INVALID_CREDENTIALS = {
    "error": {"code": "UNAUTHORIZED", "message": "Invalid credentials", "details": {}}
}


@pytest.mark.parametrize("login", ["alice@example.com", "ALICE@example.com", "alice", "Alice"])
async def test_login_by_email_or_username(client: AsyncClient, login: str) -> None:
    registered = (await register(client)).json()["user"]

    response = await client.post(LOGIN_URL, json={"login": login, "password": PASSWORD})

    assert response.status_code == 200
    body = response.json()
    assert body["user"] == registered
    assert body["access_token"]
    assert body["expires_in"] == 15 * 60
    assert "httponly" in refresh_cookie_header(response).lower()


async def test_wrong_password_is_unauthorized_without_naming_the_field(
    client: AsyncClient,
) -> None:
    await register(client)

    response = await client.post(LOGIN_URL, json={"login": "alice", "password": "wrong-pass"})

    assert response.status_code == 401
    assert response.json() == INVALID_CREDENTIALS
    assert "set-cookie" not in response.headers


async def test_unknown_login_gives_the_same_error(client: AsyncClient) -> None:
    await register(client)

    response = await client.post(LOGIN_URL, json={"login": "nobody", "password": PASSWORD})

    assert response.status_code == 401
    assert response.json() == INVALID_CREDENTIALS


@pytest.mark.parametrize("payload", [{}, {"login": "", "password": "x"}, {"login": "alice"}])
async def test_missing_fields_are_validation_errors(
    client: AsyncClient, payload: dict[str, str]
) -> None:
    response = await client.post(LOGIN_URL, json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
