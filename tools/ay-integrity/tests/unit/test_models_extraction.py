"""
version: 1
path: tools/ay-integrity/tests/unit/test_models_extraction.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-520
Description: `pydantic` extractor on inline sources (models, fields, inherited fields,
             reads / writes / returns) and `fastapi` extractor on recorded routes or the
             OpenAPI document.
"""

import json
from pathlib import Path

import pytest

from ayintegrity.extractors.base import ExtractOptions
from ayintegrity.extractors.fastapi import ROUTES_FILE, FastAPIExtractor
from ayintegrity.extractors.pydantic import PydanticExtractor

SOURCES = {
    "src/app/__init__.py": "",
    "src/app/models.py": (
        "from typing import ClassVar, Optional\n"
        "import pydantic\n"
        "from pydantic import BaseModel\n\n\n"
        "class Base(BaseModel):\n    name: str\n    _secret: int = 0\n"
        "    kind: ClassVar[str] = 'x'\n\n\n"
        "class Word(Base):\n    start: float\n    spk: Optional[str] = None\n\n\n"
        "class Other(pydantic.BaseModel):\n    value: int\n\n\n"
        "class Plain:\n    text: str\n"
    ),
    "src/app/services.py": (
        "from app.models import Word, Plain\n"
        "from app import models\n\n\n"
        "def relabel(word: Word, plain: Plain, label: 'Word | None' = None) -> 'Word':\n"
        "    word.spk = word.name\n"
        "    plain.text = word.start\n"
        "    return word\n\n\n"
        "def build(words: list[Word]) -> list[models.Other]:\n"
        "    return []\n\n\n"
        "class Store:\n"
        "    def first(self, label: Optional[Word]) -> None:\n"
        "        del label.spk\n"
    ),
}


def _extract() -> tuple[dict[str, str], set[tuple[str, str, str]]]:
    result = PydanticExtractor().extract(SOURCES, ExtractOptions())
    nodes = {n.id: n.kind for n in result.nodes}
    return nodes, {(e.source, e.kind, e.target) for e in result.edges}


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-520.2")
def test_models_and_their_fields_are_nodes() -> None:
    nodes, _edges = _extract()
    assert nodes == {
        "model:app.models.Base": "model",
        "attribute:app.models.Base.name": "attribute",
        "model:app.models.Word": "model",
        "attribute:app.models.Word.start": "attribute",
        "attribute:app.models.Word.spk": "attribute",
        "model:app.models.Other": "model",
        "attribute:app.models.Other.value": "attribute",
    }  # private and ClassVar fields, and non-model classes, are not nodes


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-520.2")
def test_attribute_accesses_on_model_parameters_give_reads_and_writes() -> None:
    _nodes, edges = _extract()
    relabel, first = "function:app.services.relabel", "function:app.services.Store.first"
    assert edges == {
        (relabel, "writes", "attribute:app.models.Word.spk"),
        (relabel, "reads", "attribute:app.models.Base.name"),  # inherited field
        (relabel, "reads", "attribute:app.models.Word.start"),
        (relabel, "returns", "model:app.models.Word"),  # quoted annotation
        ("function:app.services.build", "returns", "model:app.models.Other"),  # list[mod.X]
        (first, "writes", "attribute:app.models.Word.spk"),  # del on Optional[Word]
    }


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-520.1")
def test_routes_from_the_recorded_run(tmp_path: Path) -> None:
    (tmp_path / ROUTES_FILE).parent.mkdir()
    routes = [
        {"method": "POST", "path": "/api/items", "operation_id": "createItem",
         "handler": "shop.api.create_item", "request_models": ["shop.models.Item"],
         "response_models": ["shop.models.Item"]},
    ]  # fmt: skip
    (tmp_path / ROUTES_FILE).write_text(json.dumps(routes), encoding="utf-8")
    result = FastAPIExtractor().extract({}, ExtractOptions(root=str(tmp_path)))
    assert [(n.id, n.attrs) for n in result.nodes] == [
        ("http_route:POST /api/items",
         {"method": "POST", "path": "/api/items", "operation_id": "createItem"}),
    ]  # fmt: skip
    assert {(e.source, e.kind, e.target) for e in result.edges} == {
        ("http_route:POST /api/items", "handles", "function:shop.api.create_item"),
        ("http_route:POST /api/items", "reads", "model:shop.models.Item"),
        ("http_route:POST /api/items", "returns", "model:shop.models.Item"),
    }
    assert result.errors == []


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-520.1")
def test_without_recorded_routes_they_come_from_the_openapi_document(tmp_path: Path) -> None:
    document = {"paths": {"/api/x": {"get": {"operationId": "getX"}, "summary": "s"}}}
    (tmp_path / "openapi.json").write_text(json.dumps(document), encoding="utf-8")
    result = FastAPIExtractor().extract(
        {}, ExtractOptions(root=str(tmp_path), openapi_file="openapi.json")
    )
    assert [(n.id, n.attrs["operation_id"]) for n in result.nodes] == [
        ("http_route:GET /api/x", "getX")
    ]
    assert result.edges == []
    assert result.errors == [
        ("openapi.json", 1, "route handlers unknown: run `ayintegrity contracts` to record them")
    ]
    nothing = FastAPIExtractor().extract({}, ExtractOptions(root=str(tmp_path), openapi_file="no"))
    assert (nothing.nodes, nothing.errors) == ([], [])
