import hashlib
import secrets
from datetime import datetime, timedelta
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

JWT_ALGORITHM = "HS256"

_hasher = PasswordHasher()  # argon2id with library defaults


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


class InvalidTokenError(Exception):
    pass


def create_access_token(user_id: UUID, *, secret: str, ttl: timedelta, now: datetime) -> str:
    claims = {"sub": str(user_id), "iat": int(now.timestamp()), "exp": int((now + ttl).timestamp())}
    return jwt.encode(claims, secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str, *, secret: str, now: datetime) -> UUID:
    """Validate the signature and check issue time and expiry against the injected clock."""
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            options={"verify_exp": False, "verify_iat": False, "require": ["sub", "exp"]},
        )
        expires_at = int(claims["exp"])
        issued_at = int(claims["iat"]) if "iat" in claims else None
        user_id = UUID(str(claims["sub"]))
    except (jwt.PyJWTError, ValueError, TypeError, OverflowError) as exc:
        raise InvalidTokenError from exc
    timestamp = now.timestamp()
    if issued_at is not None and timestamp < issued_at:
        raise InvalidTokenError("token issued in the future")
    if timestamp >= expires_at:
        raise InvalidTokenError("token expired")
    return user_id


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    # The token itself is 256 random bits, so a fast hash is sufficient.
    return hashlib.sha256(token.encode()).hexdigest()
