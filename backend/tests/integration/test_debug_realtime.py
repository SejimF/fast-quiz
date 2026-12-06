import pytest
from httpx import AsyncClient

from app.core.config import Settings
from tests.fakes import RecordingCentrifugo
from tests.integration.auth_helpers import bearer, register

PING_URL = "/api/v1/debug/realtime/ping"


@pytest.fixture(params=[True], ids=["debug"])
def app_settings(settings: Settings, request: pytest.FixtureRequest) -> Settings:
    return settings.model_copy(update={"debug": request.param})


async def test_ping_publishes_to_own_personal_channel(
    client: AsyncClient, centrifugo: RecordingCentrifugo
) -> None:
    alice = (await register(client)).json()
    await register(client, email="bob@example.com", username="bob")

    response = await client.post(PING_URL, headers=bearer(alice["access_token"]))

    assert response.status_code == 202
    [(channel, envelope)] = centrifugo.published
    assert channel == f"personal:#{alice['user']['id']}"
    assert envelope["type"] == "debug.ping"


async def test_ping_succeeds_when_centrifugo_fails(
    client: AsyncClient, centrifugo: RecordingCentrifugo
) -> None:
    alice = (await register(client)).json()
    centrifugo.fail = True

    response = await client.post(PING_URL, headers=bearer(alice["access_token"]))

    assert response.status_code == 202


@pytest.mark.parametrize("app_settings", [False], indirect=True, ids=["no-debug"])
async def test_ping_absent_without_debug(client: AsyncClient) -> None:
    alice = (await register(client)).json()

    response = await client.post(PING_URL, headers=bearer(alice["access_token"]))

    assert response.status_code == 404
