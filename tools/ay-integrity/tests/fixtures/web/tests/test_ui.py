"""
version: 1
path: tools/ay-integrity/tests/fixtures/web/tests/test_ui.py
project: AyFondation/ay-integrity
requirements: XX-FUN-100
Description: fixture browser tests — conforming exchange, wrong field type, missing field,
             exchange with another origin, navigation between two pages.
"""

import pytest
from playwright.sync_api import Page

import conftest


@pytest.mark.functional
@pytest.mark.req("XX-FUN-100.1")
def test_count(page: Page, app_url: str) -> None:
    page.goto(f"{app_url}/index.html")
    page.wait_for_selector("text=3 items")


@pytest.mark.functional
@pytest.mark.req("XX-FUN-100.1")
def test_wrong_type(page: Page, app_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(conftest, "ITEMS", {"items": [{"name": 1}], "total": "3"})
    page.goto(f"{app_url}/index.html")
    page.wait_for_selector("text=3 items")


@pytest.mark.functional
@pytest.mark.req("XX-FUN-100.1")
def test_missing_field(page: Page, app_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(conftest, "ITEMS", {"items": []})
    page.goto(f"{app_url}/index.html")
    page.wait_for_selector("text=undefined items")


@pytest.mark.functional
@pytest.mark.req("XX-FUN-100.1")
def test_other_origin(
    page: Page, app_url: str, other_origin: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(conftest, "ITEMS", {"total": "not checked"})
    page.goto(f"{app_url}/index.html?from={other_origin}")
    page.wait_for_selector("text=not checked items")


@pytest.mark.functional
@pytest.mark.req("XX-FUN-100.1")
def test_navigation(page: Page, app_url: str) -> None:
    page.goto(f"{app_url}/index.html")
    page.wait_for_selector("text=3 items")
    page.goto(f"{app_url}/other.html")
    page.wait_for_selector("text=other")
