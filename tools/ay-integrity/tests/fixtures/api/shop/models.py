"""
version: 1
path: tools/ay-integrity/tests/fixtures/api/shop/models.py
project: AyFondation/ay-integrity
requirements: XX-FUN-100
Description: fixture data models.
"""

from enum import StrEnum

from pydantic import BaseModel


class Status(StrEnum):
    """Requirements: XX-FUN-100"""

    draft = "draft"
    published = "published"


class Named(BaseModel):
    """Requirements: XX-FUN-100"""

    name: str


class Item(Named):
    """An item of the shop.

    Requirements: XX-FUN-110
    """

    price: float | None = None
    tags: list[str] = []
    status: Status = Status.draft
    extra: dict[str, int] = {}


class ItemList(BaseModel):
    """Requirements: XX-FUN-100"""

    items: list[Item]
    total: int
