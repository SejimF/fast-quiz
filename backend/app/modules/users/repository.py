from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User


class UsersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, user_id: UUID) -> User | None:
        return await self._session.get(User, user_id)

    async def find_by_login(self, login: str) -> User | None:
        # email and username are citext, so the comparison ignores case.
        query = select(User).where(or_(User.email == login, User.username == login))
        return (await self._session.execute(query)).scalar_one_or_none()

    async def taken_fields(self, email: str, username: str) -> set[str]:
        query = select(User.email, User.username).where(
            or_(User.email == email, User.username == username)
        )
        taken: set[str] = set()
        for row in await self._session.execute(query):
            if row.email.lower() == email.lower():
                taken.add("email")
            if row.username.lower() == username.lower():
                taken.add("username")
        return taken

    async def add(
        self, *, email: str, username: str, display_name: str, password_hash: str
    ) -> User:
        user = User(
            email=email, username=username, display_name=display_name, password_hash=password_hash
        )
        self._session.add(user)
        await self._session.flush()
        await self._session.refresh(user)
        return user
