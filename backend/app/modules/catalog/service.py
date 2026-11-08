from collections.abc import Sequence
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import cache_keys, db
from app.core.cache import Cache, bump_after_commit, invalidate_after_commit
from app.core.db import get_session
from app.core.errors import validation_error
from app.core.text import slugify
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import CategoryList, CategoryOut, TagList, TagOut

CATEGORIES_TTL_S = 24 * 3600
AUTOCOMPLETE_TTL_S = 10 * 60


class CatalogService:
    def __init__(self, session: AsyncSession, cache: Cache) -> None:
        self._session = session
        self._repo = CatalogRepository(session)
        self._cache = cache

    # --- reads (cache-aside) ---

    async def list_categories(self) -> list[CategoryOut]:
        async def load() -> CategoryList:
            rows = await self._repo.all_categories()
            return CategoryList([CategoryOut.model_validate(row) for row in rows])

        cached = await self._cache.get_or_load(
            cache_keys.categories_all(), CATEGORIES_TTL_S, load, CategoryList
        )
        return cached.root

    async def autocomplete_categories(self, query: str) -> list[CategoryOut]:
        try:
            slug_query = slugify(query)
        except ValueError:
            return await self.list_categories()

        async def load() -> CategoryList:
            rows = await self._repo.autocomplete_categories(slug_query)
            return CategoryList([CategoryOut.model_validate(row) for row in rows])

        version = await self._cache.version(cache_keys.category_autocomplete_version())
        if version is None:  # Redis unavailable: read the database directly
            return (await load()).root
        key = cache_keys.category_autocomplete(version, slug_query)
        return (await self._cache.get_or_load(key, AUTOCOMPLETE_TTL_S, load, CategoryList)).root

    async def autocomplete_tags(self, query: str) -> list[TagOut]:
        normalized = query.strip().lower()
        if not normalized:
            return []

        async def load() -> TagList:
            rows = await self._repo.autocomplete_tags(normalized)
            return TagList([TagOut.model_validate(row) for row in rows])

        key = cache_keys.tag_autocomplete(normalized)
        return (await self._cache.get_or_load(key, AUTOCOMPLETE_TTL_S, load, TagList)).root

    # --- writes ---

    async def create_category(self, name: str, author_id: UUID) -> tuple[CategoryOut, bool]:
        """Create or return the existing category with the same slug; commits."""
        category, created = await self.resolve_category(name=name, author_id=author_id)
        await db.commit(self._session)
        return category, created

    async def resolve_category(
        self, *, author_id: UUID, name: str | None = None, category_id: UUID | None = None
    ) -> tuple[CategoryOut, bool]:
        """Inside the caller's transaction: existing category by id, or get-or-create by name."""
        if category_id is not None:
            existing = await self._repo.get_category(category_id)
            if existing is None:
                raise validation_error({"category": "Category not found"})
            return CategoryOut.model_validate(existing), False
        if name is None:
            raise validation_error({"category": "Either id or name is required"})
        try:
            slug = slugify(name)
        except ValueError as exc:
            raise validation_error({"name": "Name is blank"}) from exc
        row, created = await self._repo.get_or_create_category(
            name=" ".join(name.split()), slug=slug, created_by=author_id
        )
        if created:
            invalidate_after_commit(self._session, self._cache, cache_keys.categories_all())
            bump_after_commit(
                self._session, self._cache, cache_keys.category_autocomplete_version()
            )
        return CategoryOut.model_validate(row), created

    async def categories_by_ids(self, ids: Sequence[UUID]) -> dict[UUID, CategoryOut]:
        rows = await self._repo.categories_by_ids(list(set(ids)))
        return {row.id: CategoryOut.model_validate(row) for row in rows}

    async def tags_by_ids(self, ids: Sequence[UUID]) -> dict[UUID, TagOut]:
        rows = await self._repo.tags_by_ids(list(set(ids)))
        return {row.id: TagOut.model_validate(row) for row in rows}

    async def find_tag(self, name: str) -> TagOut | None:
        tag = await self._repo.tag_by_name(name.strip().lower())
        return TagOut.model_validate(tag) if tag else None

    async def ensure_tags(self, names: Sequence[str]) -> list[TagOut]:
        """Inside the caller's transaction: create missing tags, return all of them."""
        return [TagOut.model_validate(tag) for tag in await self._repo.ensure_tags(names)]


def get_catalog_service(
    request: Request, session: Annotated[AsyncSession, Depends(get_session)]
) -> CatalogService:
    return CatalogService(session, request.app.state.cache)
