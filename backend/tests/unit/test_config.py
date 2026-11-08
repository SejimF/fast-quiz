import pytest
from pydantic import ValidationError

from app.core.config import Settings

REQUIRED = {
    "DATABASE_URL": "postgresql+asyncpg://u:p@h:5432/db",
    "REDIS_URL": "redis://h:6379/0",
    "JWT_SECRET": "x" * 32,
    "CENTRIFUGO_API_URL": "http://c:8000/api",
    "CENTRIFUGO_API_KEY": "key",
    "CENTRIFUGO_TOKEN_SECRET": "token-secret",
}


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for name in REQUIRED:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


@pytest.mark.parametrize("missing", sorted(REQUIRED))
def test_missing_required_var_raises_clear_error(env: pytest.MonkeyPatch, missing: str) -> None:
    for name, value in REQUIRED.items():
        if name != missing:
            env.setenv(name, value)

    with pytest.raises(ValidationError) as exc_info:
        Settings()

    assert missing.lower() in str(exc_info.value).lower()


def test_settings_load_from_environment(env: pytest.MonkeyPatch) -> None:
    for name, value in REQUIRED.items():
        env.setenv(name, value)

    settings = Settings()

    assert settings.database_url == REQUIRED["DATABASE_URL"]
    assert settings.redis_url == REQUIRED["REDIS_URL"]
    assert settings.cors_origins == ["http://localhost:5173"]


def test_short_jwt_secret_rejected(env: pytest.MonkeyPatch) -> None:
    for name, value in REQUIRED.items():
        env.setenv(name, value)
    env.setenv("JWT_SECRET", "x" * 31)  # HS256 needs at least 32 bytes (RFC 7518, 3.2)

    with pytest.raises(ValidationError) as exc_info:
        Settings()

    assert "jwt_secret" in str(exc_info.value).lower()
