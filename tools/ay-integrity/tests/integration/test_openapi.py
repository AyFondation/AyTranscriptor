"""
version: 1
path: tools/ay-integrity/tests/integration/test_openapi.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-410, AYI-FUN-520, AYI-TEC-130
Description: OpenAPI and routes of the `api` fixture application, loaded in a subprocess —
             never imported by the tool's process; deterministic serialisation; load errors.
"""

import json
import sys
from pathlib import Path

import pytest
from tests.helpers import inject

from ayintegrity.contracts.openapi import (
    OpenAPIError,
    format_document,
    load_application,
    read_document,
)


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-410.1", "AYI-TEC-130.1")
def test_application_is_loaded_in_a_subprocess(api_project: Path) -> None:
    document, routes = load_application(api_project, "shop.main:create_app")
    assert "shop" not in sys.modules and "shop.main" not in sys.modules
    assert document["info"] == {"title": "Shop", "version": "1.0.0"}
    assert sorted((r["method"], r["path"], r["handler"]) for r in routes) == [
        ("GET", "/api/health", "shop.main.health"),
        ("GET", "/api/items", "shop.api.list_items"),
        ("GET", "/api/items/{item_id}", "shop.api.get_item"),
        ("POST", "/api/items", "shop.api.create_item"),
    ]
    create = next(r for r in routes if r["operation_id"] == "createItem")
    assert (create["request_models"], create["response_models"]) == (
        ["shop.models.Item"],
        ["shop.models.Item"],
    )


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-410.1")
def test_an_application_object_works_too(api_project: Path) -> None:
    with (api_project / "shop/main.py").open("a", encoding="utf-8") as handle:
        handle.write("\n\napp = create_app()\n")
    document, _routes = load_application(api_project, "shop.main:app")
    assert "/api/items" in document["paths"]


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-410.1")
@pytest.mark.parametrize(
    ("spec", "message"),
    [
        ("shop.main", "expected 'module:attribute'"),
        ("shop.nothing:create_app", "cannot load shop.nothing:create_app: ModuleNotFoundError"),
        ("shop.main:missing", "cannot load shop.main:missing: AttributeError"),
    ],
)
def test_load_errors_are_reported(api_project: Path, spec: str, message: str) -> None:
    with pytest.raises(OpenAPIError, match=message):
        load_application(api_project, spec)


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-410.2")
def test_serialisation_is_deterministic(api_project: Path) -> None:
    first, _ = load_application(api_project, "shop.main:create_app")
    second, _ = load_application(api_project, "shop.main:create_app")
    text = format_document(first)
    assert text == format_document(second)
    assert text.endswith("}\n") and text.startswith('{\n  "components": {')
    assert list(json.loads(text)) == sorted(json.loads(text))


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-410.3")
def test_a_document_is_read_or_reported(api_project: Path) -> None:
    document = read_document(api_project / "contracts/openapi.json")
    assert document["openapi"].startswith("3.")
    inject(api_project, "contracts/openapi.json", '"openapi"', "openapi")
    with pytest.raises(OpenAPIError, match=r"openapi\.json"):
        read_document(api_project / "contracts/openapi.json")
