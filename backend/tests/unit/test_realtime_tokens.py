import uuid
from datetime import timedelta

import jwt
import pytest

from app.modules.realtime.tokens import (
    CONNECTION_TOKEN_TTL,
    create_connection_token,
    create_subscription_token,
)
from tests.clock import FrozenClock

SECRET = "centrifugo-secret-with-enough-length-for-hs256"
USER_ID = uuid.UUID("01900000-0000-7000-8000-000000000001")


def _decode(token: str, secret: str = SECRET) -> dict[str, object]:
    claims: dict[str, object] = jwt.decode(
        token, secret, algorithms=["HS256"], options={"verify_exp": False}
    )
    return claims


def test_connection_token_ttl_is_ten_minutes() -> None:
    assert timedelta(minutes=10) == CONNECTION_TOKEN_TTL


def test_connection_token_claims() -> None:
    clock = FrozenClock()

    token = create_connection_token(USER_ID, secret=SECRET, now=clock.now())

    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    claims = _decode(token)
    assert claims["sub"] == str(USER_ID)
    assert claims["iat"] == int(clock.now().timestamp())
    assert claims["exp"] == int((clock.now() + timedelta(minutes=10)).timestamp())


def test_connection_token_rejected_with_other_secret() -> None:
    token = create_connection_token(USER_ID, secret=SECRET, now=FrozenClock().now())

    with pytest.raises(jwt.InvalidSignatureError):
        _decode(token, secret="another-secret-with-enough-length-for-hs256")


def test_subscription_token_claims() -> None:
    clock = FrozenClock()

    token = create_subscription_token(USER_ID, channel="room:abc", secret=SECRET, now=clock.now())

    claims = _decode(token)
    assert claims["sub"] == str(USER_ID)
    assert claims["channel"] == "room:abc"
    assert claims["exp"] == int((clock.now() + timedelta(minutes=10)).timestamp())
