"""
version: 1
path: tools/ay-integrity/tests/fixtures/api/shop/services.py
project: AyFondation/ay-integrity
requirements: XX-FUN-100
Description: fixture services working on the models.
"""

from shop.models import Item, ItemList


def catalogue(items: list[Item]) -> ItemList:
    """Requirements: XX-FUN-100"""
    return ItemList(items=items, total=len(items))


def rename(item: Item, name: str) -> Item:
    """Requirements: XX-FUN-110"""
    item.name = name
    return item


def priced(item: Item | None) -> bool:
    """Requirements: XX-FUN-110"""
    return item is not None and item.price is not None
