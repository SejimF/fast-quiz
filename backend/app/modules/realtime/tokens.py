"""JWTs for Centrifugo clients (connection and channel subscription)."""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

import jwt

from app.core.security import JWT_ALGORITHM

CONNECTION_TOKEN_TTL = timedelta(minutes=10)
SUBSCRIPTION_TOKEN_TTL = timedelta(minutes=10)


def _claims(user_id: UUID, now: datetime, ttl: timedelta) -> dict[str, Any]:
    return {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int((now + ttl).timestamp()),
    }


def create_connection_token(user_id: UUID, *, secret: str, now: datetime) -> str:
    return jwt.encode(_claims(user_id, now, CONNECTION_TOKEN_TTL), secret, algorithm=JWT_ALGORITHM)


def create_subscription_token(user_id: UUID, *, channel: str, secret: str, now: datetime) -> str:
    claims = _claims(user_id, now, SUBSCRIPTION_TOKEN_TTL) | {"channel": channel}
    return jwt.encode(claims, secret, algorithm=JWT_ALGORITHM)
