from typing import Any

from httpx import AsyncClient, Response

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/users/me"
REFRESH_COOKIE = "refresh_token"
PASSWORD = "s3cret-pass"


def registration(**override: Any) -> dict[str, Any]:
    return {
        "email": "alice@example.com",
        "username": "alice",
        "password": PASSWORD,
        "display_name": "Alice",
        **override,
    }


async def register(client: AsyncClient, **override: Any) -> Response:
    response = await client.post(REGISTER_URL, json=registration(**override))
    assert response.status_code == 201, response.text
    return response


def refresh_cookie_header(response: Response) -> str:
    headers = [h for h in response.headers.get_list("set-cookie") if h.startswith(REFRESH_COOKIE)]
    assert len(headers) == 1, response.headers
    return headers[0]


def refresh_token_of(response: Response) -> str:
    return refresh_cookie_header(response).split(";", 1)[0].split("=", 1)[1]


def bearer(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}
