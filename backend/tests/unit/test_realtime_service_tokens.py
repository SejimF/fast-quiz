import uuid
from datetime import timedelta

import jwt

from app.modules.realtime.events import InMemorySeqSource
from app.modules.realtime.service import RealtimeService, personal_channel
from tests.clock import FrozenClock
from tests.fakes import RecordingCentrifugo

SECRET = "centrifugo-secret-with-enough-length-for-hs256"
USER_ID = uuid.UUID("01900000-0000-7000-8000-000000000001")


def test_personal_channel_is_user_limited() -> None:
    assert personal_channel(USER_ID) == f"personal:#{USER_ID}"


def test_subscription_token_uses_service_secret_and_clock() -> None:
    clock = FrozenClock()
    service = RealtimeService(
        client=RecordingCentrifugo(), seq=InMemorySeqSource(), clock=clock, token_secret=SECRET
    )

    token = service.subscription_token(USER_ID, "room:1")

    claims = jwt.decode(token, SECRET, algorithms=["HS256"], options={"verify_exp": False})
    assert claims["sub"] == str(USER_ID)
    assert claims["channel"] == "room:1"
    assert claims["exp"] == int((clock.now() + timedelta(minutes=10)).timestamp())
