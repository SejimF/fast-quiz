from datetime import datetime
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import RefreshToken


class RefreshTokensRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, *, user_id: UUID, token_hash: str, expires_at: datetime) -> None:
        self._session.add(
            RefreshToken(user_id=user_id, token_hash=token_hash, expires_at=expires_at)
        )
        await self._session.flush()

    async def revoke_active(self, token_hash: str, now: datetime) -> UUID | None:
        """Atomically revoke a live token and return its owner, or None if it is not live.

        Concurrent callers with the same token block on the row lock; after the winner
        commits, the WHERE clause is re-evaluated and the others get no row.
        """
        query = (
            update(RefreshToken)
            .where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > now,
            )
            .values(revoked_at=now)
            .returning(RefreshToken.user_id)
        )
        return (await self._session.execute(query)).scalar_one_or_none()
