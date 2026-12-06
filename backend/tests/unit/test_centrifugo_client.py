import json
from typing import Any

import httpx
import pytest

from app.modules.realtime.client import CentrifugoError, HttpCentrifugoClient

API_URL = "http://centrifugo:8000/api"
API_KEY = "test-api-key"


def _client(responder: Any, calls: list[httpx.Request]) -> HttpCentrifugoClient:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return responder(request)

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return HttpCentrifugoClient(api_url=API_URL, api_key=API_KEY, http=http)


def _ok(_: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"result": {}})


async def test_publish_posts_channel_and_data_with_api_key() -> None:
    calls: list[httpx.Request] = []

    await _client(_ok, calls).publish("personal:#1", {"type": "x"})

    [request] = calls
    assert str(request.url) == f"{API_URL}/publish"
    assert request.headers["X-API-Key"] == API_KEY
    assert json.loads(request.content) == {"channel": "personal:#1", "data": {"type": "x"}}


async def test_broadcast_posts_channels() -> None:
    calls: list[httpx.Request] = []

    def ok(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"result": {"responses": [{"result": {}}]}})

    await _client(ok, calls).broadcast(["a", "b"], {"k": 1})

    assert str(calls[0].url) == f"{API_URL}/broadcast"
    assert json.loads(calls[0].content) == {"channels": ["a", "b"], "data": {"k": 1}}


async def test_disconnect_posts_user() -> None:
    calls: list[httpx.Request] = []

    await _client(_ok, calls).disconnect("user-1")

    assert str(calls[0].url) == f"{API_URL}/disconnect"
    assert json.loads(calls[0].content) == {"user": "user-1"}


async def test_top_level_error_raises() -> None:
    def failing(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"error": {"code": 102, "message": "unknown channel"}})

    with pytest.raises(CentrifugoError, match="unknown channel"):
        await _client(failing, []).publish("bad:x", {})


async def test_broadcast_item_error_raises() -> None:
    def partial(_: httpx.Request) -> httpx.Response:
        body = {
            "result": {"responses": [{"result": {}}, {"error": {"code": 102, "message": "no"}}]}
        }
        return httpx.Response(200, json=body)

    with pytest.raises(CentrifugoError):
        await _client(partial, []).broadcast(["a", "b"], {})


async def test_http_status_error_raises() -> None:
    def down(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with pytest.raises(CentrifugoError):
        await _client(down, []).publish("a", {})
