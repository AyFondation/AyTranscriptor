"""
version: 2
path: tools/ay-integrity/tests/unit/test_runtime_contract.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-340
Description: runtime contract validation (R030) without a browser — exchanges checked against
             the `api` fixture contract (operation, documented status, request and response
             bodies) and the built-in schema check (every supported keyword).
"""

import json
from pathlib import Path
from typing import Any

import pytest
from tests.helpers import FIXTURES

from ayintegrity.contracts.runtime import Exchange, check_exchange, load_contract, validate

CONTRACT = load_contract(FIXTURES / "api/contracts/openapi.json")
JSON = "application/json; charset=utf-8"
LIST = "`list_items_api_items_get` (GET /api/items)"


def exchange(
    method: str, path: str, status: int, response: Any = None, request: Any = None
) -> Exchange:
    return Exchange(
        method,
        path,
        status,
        request_type=JSON if request is not None else "",
        request_body=None if request is None else json.dumps(request).encode(),
        response_type=JSON if response is not None else "text/html",
        response_body=None if response is None else json.dumps(response).encode(),
    )


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-340.1", "AYI-FUN-340.3", "AYI-FUN-340.4")
@pytest.mark.parametrize(
    ("sent", "messages"),
    [
        (exchange("GET", "/api/items", 200, {"items": [], "total": 1}), []),
        (
            exchange("GET", "/api/items", 200, {"items": [{"name": "a", "price": "1"}]}),
            [
                f"{LIST} response 200 $.total: required field missing",
                f"{LIST} response 200 $.items[0].price: string matches none of the allowed schemas",
            ],
        ),
        (
            exchange("GET", "/api/items/3", 200, {"name": "a", "status": "gone"}),
            [
                "`get_item_api_items__item_id__get` (GET /api/items/{item_id}) response 200 "
                '$.status: "gone" is not one of ["draft", "published"]'
            ],
        ),
        (
            exchange("POST", "/api/items", 200, {"name": "a"}, request={"price": 2}),
            ["`createItem` (POST /api/items) request body $.name: required field missing"],
        ),
        (
            exchange("GET", "/api/items", 500),
            [f"{LIST} response status 500 not documented (200)"],
        ),
        (
            exchange("DELETE", "/api/items", 200),
            ["DELETE /api/items: no operation of the contract"],
        ),
        (exchange("GET", "/js/app.js", 200), []),  # not under the API prefix
        (exchange("GET", "/api/items", 200, None), []),  # not JSON: body not validated
    ],
)
def test_exchanges_are_checked_against_their_operation(sent: Exchange, messages: list[str]) -> None:
    assert check_exchange(CONTRACT, sent) == messages


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-340.1")
def test_a_body_announced_as_json_must_parse() -> None:
    sent = Exchange("GET", "/api/items", 200, response_type=JSON, response_body=b"{oops")
    assert check_exchange(CONTRACT, sent) == [f"{LIST} response 200 $: body is not valid JSON"]


DOCUMENT: dict[str, Any] = {
    "components": {
        "schemas": {"A/B": {"type": "integer"}, "N": {"type": "string", "nullable": True}}
    }
}


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-340.4")
@pytest.mark.parametrize(
    ("schema", "value", "found"),
    [
        ({"$ref": "#/components/schemas/A~1B"}, 1.0, []),  # integral float is an integer
        ({"$ref": "#/components/schemas/A~1B"}, 1.5, [("$", "expected integer, got number")]),
        ({"$ref": "#/components/schemas/A~1B"}, True, [("$", "expected integer, got boolean")]),
        ({"$ref": "#/components/schemas/N"}, None, []),
        ({"$ref": "other.json#/X"}, 1, []),  # external references are not followed
        ({"type": ["string", "null"]}, None, []),
        ({"const": 1}, 2, [("$", "2 is not 1")]),
        (
            {"oneOf": [{"type": "integer"}, {"type": "number"}]},
            1,
            [("$", "integer matches several `oneOf` schemas")],
        ),
        (
            {"allOf": [{"required": ["a"]}, {"required": ["b"]}]},
            {"a": 1},
            [("$.b", "required field missing")],
        ),
        (
            {"properties": {"a": {}}, "additionalProperties": False},
            {"a": 1, "z": 2},
            [("$.z", "field not in the contract")],
        ),
        (
            {"additionalProperties": {"type": "string"}},
            {"k": 1},
            [("$.k", "expected string, got integer")],
        ),
        ({"items": {"type": "boolean"}}, [True, "x"], [("$[1]", "expected boolean, got string")]),
        ({"type": "object"}, [], [("$", "expected object, got array")]),
        ("not a schema", 1, []),
    ],
)
def test_schema_keywords(schema: Any, value: Any, found: list[tuple[str, str]]) -> None:
    assert validate(schema, value, DOCUMENT) == found


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-340.3")
def test_without_a_common_prefix_only_known_operations_are_checked(tmp_path: Path) -> None:
    document = {
        "paths": {
            "/items": {"get": {"operationId": "items", "responses": {"200": {}}}},
            "/health": {"get": {"operationId": "health", "responses": {"200": {}}}},
            "/x": {"get": {"responses": {}}},  # no operationId: skipped
        }
    }
    path = tmp_path / "openapi.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    contract = load_contract(path)
    assert contract.prefix == "/"
    assert check_exchange(contract, exchange("POST", "/items", 200)) == []
    assert check_exchange(contract, exchange("GET", "/items", 404)) == [
        "`items` (GET /items) response status 404 not documented (200)"
    ]
