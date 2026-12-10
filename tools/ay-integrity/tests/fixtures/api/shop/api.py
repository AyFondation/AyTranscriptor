"""
version: 1
path: tools/ay-integrity/tests/fixtures/api/shop/api.py
project: AyFondation/ay-integrity
requirements: XX-FUN-100
Description: fixture HTTP routes.
"""

from fastapi import APIRouter

from shop import services
from shop.models import Item, ItemList

router = APIRouter(prefix="/api")
_ITEMS: list[Item] = []


@router.get("/items")
def list_items() -> ItemList:
    """Requirements: XX-FUN-100"""
    return services.catalogue(_ITEMS)


@router.post("/items", operation_id="createItem")
def create_item(item: Item) -> Item:
    """Requirements: XX-FUN-110"""
    if not services.priced(item):
        item = services.rename(item, item.name.strip())
    _ITEMS.append(item)
    return item


@router.get("/items/{item_id}")
def get_item(item_id: int, verbose: bool = False) -> Item:
    """Requirements: XX-FUN-100"""
    return _ITEMS[item_id]
