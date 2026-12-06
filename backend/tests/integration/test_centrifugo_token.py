from datetime import timedelta
from typing import Any

import jwt
from httpx import AsyncClient

from app.core.config import Settings
from tests.clock import FrozenClock
from tests.integration.auth_helpers import bearer, register

TOKEN_URL = "/api/v1/auth/centrifugo-token"


async def test_token_has_current_user_and_ten_minute_expiry(
    client: AsyncClient, settings: Settings, clock: FrozenClock
) -> None:
    registered = (await register(client)).json()

    response = await client.get(TOKEN_URL, headers=bearer(registered["access_token"]))

    assert response.status_code == 200
    claims: dict[str, Any] = jwt.decode(
        response.json()["token"],
        settings.centrifugo_token_secret,
        algorithms=["HS256"],
        options={"verify_exp": False},
    )
    assert claims["sub"] == registered["user"]["id"]
    assert claims["exp"] == int((clock.now() + timedelta(minutes=10)).timestamp())


async def test_token_requires_authentication(client: AsyncClient) -> None:
    response = await client.get(TOKEN_URL)

    assert response.status_code == 401
