from typing import Annotated, Any
from uuid import UUID

import structlog
from fastapi import Depends, FastAPI, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.db import on_commit
from app.modules.realtime.client import CentrifugoClient, CentrifugoError
from app.modules.realtime.events import SeqSource, build_envelope
from app.modules.realtime.tokens import create_connection_token, create_subscription_token

logger = structlog.get_logger(__name__)


def personal_channel(user_id: UUID) -> str:
    # User-limited channel: Centrifugo lets only the connection with this `sub` subscribe.
    return f"personal:#{user_id}"


class RealtimeService:
    def __init__(
        self,
        *,
        client: CentrifugoClient,
        seq: SeqSource,
        clock: Clock,
        token_secret: str = "",
    ) -> None:
        self._client = client
        self._seq = seq
        self._clock = clock
        self._token_secret = token_secret

    def publish_after_commit(
        self,
        session: AsyncSession,
        channel: str,
        type_: str,
        data: dict[str, Any],
        *,
        seq: int | None = None,
    ) -> None:
        """Publish the event once the session's transaction commits; drop it on rollback."""

        async def _publish() -> None:
            await self.publish_now(channel, type_, data, seq=seq)

        on_commit(session, _publish)

    async def publish_now(
        self,
        channel: str,
        type_: str,
        data: dict[str, Any],
        *,
        seq: int | None = None,
    ) -> None:
        envelope = build_envelope(
            type_,
            data,
            seq=seq if seq is not None else await self._seq.next(channel),
            now=self._clock.now(),
        )
        try:
            await self._client.publish(channel, envelope)
        except CentrifugoError:
            # Clients recover the state over REST; a lost event must not fail the request.
            logger.exception("realtime.publish_failed", channel=channel, type=type_)

    async def online_users(self, channel: str) -> set[str] | None:
        try:
            return await self._client.presence(channel)
        except CentrifugoError:
            logger.warning("realtime.presence_unavailable", channel=channel)
            return None

    def connection_token(self, user_id: UUID) -> str:
        return create_connection_token(user_id, secret=self._token_secret, now=self._clock.now())

    def subscription_token(self, user_id: UUID, channel: str) -> str:
        return create_subscription_token(
            user_id, channel=channel, secret=self._token_secret, now=self._clock.now()
        )


def get_realtime_service(request: Request) -> RealtimeService:
    return create_realtime_service(request.app)


def create_realtime_service(app: FastAPI) -> RealtimeService:
    state = app.state
    return RealtimeService(
        client=state.centrifugo,
        seq=state.realtime_seq,
        clock=state.clock,
        token_secret=state.settings.centrifugo_token_secret,
    )


Realtime = Annotated[RealtimeService, Depends(get_realtime_service)]
