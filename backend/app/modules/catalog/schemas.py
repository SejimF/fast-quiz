from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, RootModel, StringConstraints

CategoryName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class CategoryCreate(BaseModel):
    name: CategoryName


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    is_system: bool


class TagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str


class CategoryList(RootModel[list[CategoryOut]]):
    """Cache value for category lists."""


class TagList(RootModel[list[TagOut]]):
    """Cache value for tag autocomplete."""
