import pytest
from httpx import AsyncClient

from tests.integration.auth_helpers import (
    REGISTER_URL,
    refresh_cookie_header,
    register,
    registration,
)


async def test_register_returns_user_and_tokens(client: AsyncClient) -> None:
    response = await client.post(REGISTER_URL, json=registration(display_name="  Alice  "))

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"user", "access_token", "token_type", "expires_in"}
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 15 * 60
    assert body["access_token"]
    user = body["user"]
    assert set(user) == {"id", "email", "username", "display_name", "created_at"}
    assert user["email"] == "alice@example.com"
    assert user["username"] == "alice"
    assert user["display_name"] == "Alice"


async def test_register_sets_refresh_cookie_with_security_flags(client: AsyncClient) -> None:
    response = await client.post(REGISTER_URL, json=registration())

    cookie = refresh_cookie_header(response).lower()
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie
    assert "path=/api/v1/auth" in cookie
    assert f"max-age={30 * 24 * 3600}" in cookie
    assert "refresh_token" not in response.json()


async def test_username_is_stored_lowercased(client: AsyncClient) -> None:
    response = await client.post(REGISTER_URL, json=registration(username="Alice_01"))

    assert response.status_code == 201
    assert response.json()["user"]["username"] == "alice_01"


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"username": "ab"}, "username"),
        ({"username": "with-dash"}, "username"),
        ({"password": "1234567"}, "password"),
        ({"email": "not-an-email"}, "email"),
        ({"display_name": "   "}, "display_name"),
    ],
)
async def test_invalid_fields_are_reported(
    client: AsyncClient, override: dict[str, str], field: str
) -> None:
    response = await client.post(REGISTER_URL, json=registration(**override))

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert set(error["details"]["fields"]) == {field}


@pytest.mark.parametrize("email", ["alice@example.com", "ALICE@Example.COM"])
async def test_taken_email_case_insensitive(client: AsyncClient, email: str) -> None:
    await register(client)

    response = await client.post(REGISTER_URL, json=registration(email=email, username="bob"))

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"]["fields"] == {"email": "taken"}


@pytest.mark.parametrize("username", ["alice", "ALICE"])
async def test_taken_username_case_insensitive(client: AsyncClient, username: str) -> None:
    await register(client)

    response = await client.post(
        REGISTER_URL, json=registration(email="bob@example.com", username=username)
    )

    assert response.status_code == 422
    assert response.json()["error"]["details"]["fields"] == {"username": "taken"}


async def test_both_taken_fields_reported(client: AsyncClient) -> None:
    await register(client)

    response = await client.post(REGISTER_URL, json=registration())

    assert response.json()["error"]["details"]["fields"] == {"email": "taken", "username": "taken"}
