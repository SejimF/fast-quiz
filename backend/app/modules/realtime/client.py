"""Centrifugo v6 server HTTP API client (POST {api_url}/<method>, X-API-Key)."""

from typing import Any, Protocol

import httpx


class CentrifugoError(Exception):
    pass


class CentrifugoClient(Protocol):
    async def publish(self, channel: str, data: Any) -> None: ...
    async def broadcast(self, channels: list[str], data: Any) -> None: ...
    async def disconnect(self, user: str) -> None: ...
    async def presence(self, channel: str) -> set[str] | None: ...


class HttpCentrifugoClient:
    def __init__(self, *, api_url: str, api_key: str, http: httpx.AsyncClient) -> None:
        self._api_url = api_url.rstrip("/")
        self._api_key = api_key
        self._http = http

    async def _call(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            response = await self._http.post(
                f"{self._api_url}/{method}", json=payload, headers={"X-API-Key": self._api_key}
            )
            response.raise_for_status()
            body: dict[str, Any] = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise CentrifugoError(f"{method}: {exc}") from exc
        # By default Centrifugo answers 200 and reports failures in a top-level `error`.
        if error := body.get("error"):
            raise CentrifugoError(f"{method}: {error.get('code')} {error.get('message')}")
        result: dict[str, Any] = body.get("result") or {}
        return result

    async def publish(self, channel: str, data: Any) -> None:
        await self._call("publish", {"channel": channel, "data": data})

    async def broadcast(self, channels: list[str], data: Any) -> None:
        result = await self._call("broadcast", {"channels": channels, "data": data})
        # Broadcast reports errors per channel.
        errors = [item["error"] for item in result.get("responses", []) if item.get("error")]
        if errors:
            raise CentrifugoError(f"broadcast: {errors}")

    async def disconnect(self, user: str) -> None:
        await self._call("disconnect", {"user": user})

    async def presence(self, channel: str) -> set[str]:
        result = await self._call("presence", {"channel": channel})
        return {entry["user"] for entry in result.get("presence", {}).values() if entry.get("user")}
