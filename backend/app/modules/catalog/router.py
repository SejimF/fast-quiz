from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.modules.auth.dependencies import CurrentUser
from app.modules.catalog.schemas import CategoryCreate, CategoryOut, TagOut
from app.modules.catalog.service import CatalogService, get_catalog_service

router = APIRouter(tags=["catalog"])

Service = Annotated[CatalogService, Depends(get_catalog_service)]
SearchQuery = Annotated[str | None, Query(max_length=100)]


@router.get("/categories")
async def list_categories(
    _: CurrentUser, service: Service, q: SearchQuery = None
) -> list[CategoryOut]:
    if q is None:
        return await service.list_categories()
    return await service.autocomplete_categories(q)


@router.post(
    "/categories",
    status_code=status.HTTP_201_CREATED,
    responses={200: {"description": "A category with the same slug already exists"}},
)
async def create_category(
    body: CategoryCreate, user: CurrentUser, service: Service, response: Response
) -> CategoryOut:
    category, created = await service.create_category(body.name, user.id)
    if not created:
        response.status_code = status.HTTP_200_OK
    return category


@router.get("/tags")
async def autocomplete_tags(
    _: CurrentUser, service: Service, q: SearchQuery = None
) -> list[TagOut]:
    return await service.autocomplete_tags(q or "")
