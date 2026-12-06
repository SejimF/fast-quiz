import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    hash_refresh_token,
    new_refresh_token,
)
from tests.clock import FrozenClock

SECRET = "test-secret-with-enough-length-for-hs256!"
TTL = timedelta(minutes=15)
USER_ID = uuid.UUID("01900000-0000-7000-8000-000000000001")


def test_access_token_carries_subject_and_expiry() -> None:
    clock = FrozenClock()

    token = create_access_token(USER_ID, secret=SECRET, ttl=TTL, now=clock.now())

    claims = jwt.decode(token, SECRET, algorithms=["HS256"], options={"verify_exp": False})
    assert claims["sub"] == str(USER_ID)
    assert claims["exp"] == int((clock.now() + TTL).timestamp())


def test_access_token_valid_just_before_expiry() -> None:
    clock = FrozenClock()
    token = create_access_token(USER_ID, secret=SECRET, ttl=TTL, now=clock.now())

    clock.advance(TTL - timedelta(seconds=1))

    assert decode_access_token(token, secret=SECRET, now=clock.now()) == USER_ID


def test_access_token_issue_time_uses_injected_clock() -> None:
    clock = FrozenClock(datetime.now(UTC) + timedelta(days=1))
    token = create_access_token(USER_ID, secret=SECRET, ttl=TTL, now=clock.now())

    assert decode_access_token(token, secret=SECRET, now=clock.now()) == USER_ID


def test_access_token_rejected_before_issue_time() -> None:
    clock = FrozenClock()
    token = create_access_token(
        USER_ID, secret=SECRET, ttl=TTL, now=clock.now() + timedelta(seconds=1)
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, secret=SECRET, now=clock.now())


def test_access_token_rejected_after_expiry() -> None:
    clock = FrozenClock()
    token = create_access_token(USER_ID, secret=SECRET, ttl=TTL, now=clock.now())

    clock.advance(TTL + timedelta(seconds=1))

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, secret=SECRET, now=clock.now())


def test_access_token_with_foreign_signature_rejected() -> None:
    clock = FrozenClock()
    token = create_access_token(
        USER_ID, secret="another-secret-of-sufficient-length-xx", ttl=TTL, now=clock.now()
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, secret=SECRET, now=clock.now())


@pytest.mark.parametrize("garbage", ["", "abc", "a.b.c"])
def test_garbage_token_rejected(garbage: str) -> None:
    with pytest.raises(InvalidTokenError):
        decode_access_token(garbage, secret=SECRET, now=FrozenClock().now())


def test_refresh_tokens_are_random_and_hash_is_deterministic() -> None:
    first, second = new_refresh_token(), new_refresh_token()

    assert first != second
    assert len(first) >= 43  # at least 256 bits, urlsafe base64
    assert hash_refresh_token(first) == hash_refresh_token(first)
    assert hash_refresh_token(first) != hash_refresh_token(second)
    assert first not in hash_refresh_token(first)
