import logging
from typing import Any

import pytest
from httpx import AsyncClient, Response

from app.core.logging import configure_logging
from tests.integration.auth_helpers import (
    LOGIN_URL,
    LOGOUT_URL,
    ME_URL,
    PASSWORD,
    REFRESH_URL,
    REGISTER_URL,
    bearer,
    registration,
)

FORBIDDEN_KEYS = {"password", "password_hash"}


def _keys(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in _keys(v)}
    if isinstance(value, list):
        return {k for item in value for k in _keys(item)}
    return set()


async def _full_auth_flow(client: AsyncClient) -> list[Response]:
    responses = [
        await client.post(REGISTER_URL, json=registration()),
        await client.post(REGISTER_URL, json=registration()),  # duplicate -> error body
        await client.post(LOGIN_URL, json={"login": "alice", "password": PASSWORD}),
        await client.post(LOGIN_URL, json={"login": "alice", "password": "wrong-pass"}),
        await client.post(REGISTER_URL, json=registration(password="short")),  # 422
    ]
    access_token = responses[2].json()["access_token"]
    responses += [
        await client.post(REFRESH_URL),
        await client.get(ME_URL, headers=bearer(access_token)),
        await client.post(LOGOUT_URL),
    ]
    return responses


async def test_password_and_hash_never_in_responses(client: AsyncClient) -> None:
    for response in await _full_auth_flow(client):
        text = response.text
        assert PASSWORD not in text, response.request.url
        assert '"short"' not in text, text  # rejected input is not echoed back
        assert "$argon2" not in text
        if text and response.is_success:
            # Error bodies may name the *field* "password" in details.fields; that is fine.
            assert not FORBIDDEN_KEYS & _keys(response.json()), response.request.url


async def test_password_and_hash_never_in_logs(
    client: AsyncClient, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    configure_logging("DEBUG")
    caplog.set_level(logging.DEBUG)

    await _full_auth_flow(client)

    captured = capsys.readouterr()
    logs = captured.out + captured.err + caplog.text
    assert logs, "expected some log output at DEBUG level"
    assert PASSWORD not in logs
    assert "$argon2" not in logs
    assert "password_hash" not in logs
