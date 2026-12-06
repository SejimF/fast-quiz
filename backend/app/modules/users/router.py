from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.modules.auth.dependencies import CurrentUser
from app.modules.users.models import User
from app.modules.users.schemas import UserPublic, UserSearchResult

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
async def me(user: CurrentUser) -> UserPublic:
    return user


@router.get("/search")
async def search_users(
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
    q: Annotated[str, Query(min_length=1, max_length=50)],
) -> list[UserSearchResult]:
    query = q.strip()
    if not query:
        return []
    statement = (
        select(User)
        .where(User.username.istartswith(query, autoescape=True), User.id != user.id)
        .order_by(User.username)
        .limit(10)
    )
    return [UserSearchResult.model_validate(result) for result in await session.scalars(statement)]
