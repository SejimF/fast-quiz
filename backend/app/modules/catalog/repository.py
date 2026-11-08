from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import case, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models import Category, Tag

AUTOCOMPLETE_LIMIT = 10


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class CatalogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def all_categories(self) -> Sequence[Category]:
        return (await self._session.scalars(select(Category).order_by(Category.slug))).all()

    async def autocomplete_categories(self, slug_query: str) -> Sequence[Category]:
        """Prefix matches first, then substring matches (decisions.md: hybrid autocomplete)."""
        pattern = _escape_like(slug_query)
        is_prefix = Category.slug.like(f"{pattern}%", escape="\\")
        query = (
            select(Category)
            .where(Category.slug.like(f"%{pattern}%", escape="\\"))
            .order_by(case((is_prefix, 0), else_=1), Category.slug)
            .limit(AUTOCOMPLETE_LIMIT)
        )
        return (await self._session.scalars(query)).all()

    async def get_category(self, category_id: UUID) -> Category | None:
        return await self._session.get(Category, category_id)

    async def get_or_create_category(
        self, *, name: str, slug: str, created_by: UUID | None
    ) -> tuple[Category, bool]:
        """Insert unless the slug exists; safe against concurrent inserts of the same slug."""
        inserted = await self._session.scalar(
            insert(Category)
            .values(name=name, slug=slug, created_by=created_by)
            .on_conflict_do_nothing(index_elements=[Category.slug])
            .returning(Category.id)
        )
        category = await self._session.scalar(select(Category).where(Category.slug == slug))
        assert category is not None
        return category, inserted is not None

    async def autocomplete_tags(self, query: str) -> Sequence[Tag]:
        pattern = _escape_like(query.lower())
        is_prefix = Tag.name.like(f"{pattern}%", escape="\\")
        stmt = (
            select(Tag)
            .where(Tag.name.like(f"%{pattern}%", escape="\\"))
            .order_by(case((is_prefix, 0), else_=1), Tag.name)
            .limit(AUTOCOMPLETE_LIMIT)
        )
        return (await self._session.scalars(stmt)).all()

    async def categories_by_ids(self, ids: Sequence[UUID]) -> Sequence[Category]:
        if not ids:
            return []
        return (await self._session.scalars(select(Category).where(Category.id.in_(ids)))).all()

    async def tags_by_ids(self, ids: Sequence[UUID]) -> Sequence[Tag]:
        if not ids:
            return []
        return (await self._session.scalars(select(Tag).where(Tag.id.in_(ids)))).all()

    async def tag_by_name(self, name: str) -> Tag | None:
        return await self._session.scalar(select(Tag).where(Tag.name == name))

    async def ensure_tags(self, names: Sequence[str]) -> Sequence[Tag]:
        if not names:
            return []
        await self._session.execute(
            insert(Tag)
            .values([{"name": name} for name in names])
            .on_conflict_do_nothing(index_elements=[Tag.name])
        )
        return (await self._session.scalars(select(Tag).where(Tag.name.in_(names)))).all()
