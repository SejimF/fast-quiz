from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings. Values come only from the process environment."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    database_url: str
    redis_url: str
    jwt_secret: str
    centrifugo_api_url: str
    centrifugo_api_key: str
    centrifugo_token_secret: str

    access_token_ttl_min: int = 15
    refresh_token_ttl_days: int = 30
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    room_max_players: int = 50
    log_level: str = "INFO"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
