"""
version: 1
path: tools/ay-integrity/tests/functional/test_cli_contracts.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-400, AYI-FUN-410, AYI-FUN-420, AYI-FUN-430, AYI-FUN-520
Description: `ayintegrity contracts` and `check` on the `api` fixture — generation equal to the
             committed contracts, rewrite only on change, own OpenAPI document, stale
             contracts (R011), configuration errors, routes and models in the graph.
"""

import json
import re
from pathlib import Path

import pytest
from tests.helpers import FIXTURES, inject

from ayintegrity.cli import main

OPENAPI, JS = "contracts/openapi.json", "ui/contracts.js"


def cli(capsys: pytest.CaptureFixture[str], root: Path, *args: str) -> tuple[int, str, str]:
    code = main(["--root", str(root), *args])
    out, err = capsys.readouterr()
    return code, out, err


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-410.2", "AYI-FUN-420.1")
def test_contracts_equal_the_committed_ones_and_are_rewritten_only_on_change(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (api_project / OPENAPI).unlink()
    (api_project / JS).unlink()
    code, out, _err = cli(capsys, api_project, "contracts")
    assert (code, out.splitlines()) == (0, [f"written   {OPENAPI}", f"written   {JS}"])
    for rel in (OPENAPI, JS):
        expected = (FIXTURES / "api" / rel).read_text(encoding="utf-8")
        assert (api_project / rel).read_text(encoding="utf-8") == expected, rel
    code, out, _err = cli(capsys, api_project, "contracts")
    assert (code, out.splitlines()) == (0, [f"unchanged {OPENAPI}", f"unchanged {JS}"])
    assert (api_project / ".ayintegrity/routes.json").is_file()


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-410.3")
def test_a_project_document_is_used_as_is(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inject(api_project, "pyproject.toml", 'openapi_app = "shop.main:create_app"\n', "")
    document = json.loads((api_project / OPENAPI).read_text(encoding="utf-8"))
    document["paths"]["/api/extra"] = {"get": {"operationId": "extra"}}
    (api_project / OPENAPI).write_text(json.dumps(document), encoding="utf-8")
    code, out, _err = cli(capsys, api_project, "contracts")
    assert (code, out.splitlines()) == (0, [f"written   {JS}"])
    assert '"extra": Object.freeze({ method: "GET", path: "/api/extra" })' in (
        api_project / JS
    ).read_text(encoding="utf-8")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-430.1", "AYI-FUN-400.1")
def test_a_field_added_without_regeneration_is_r011(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli(capsys, api_project, "check")[0] == 0
    inject(api_project, "shop/models.py", "    price: float | None = None\n",
           '    price: float | None = None\n    color: str = ""\n')  # fmt: skip
    code, out, _err = cli(capsys, api_project, "contracts", "--check")
    assert code == 1
    assert out.splitlines() == [
        f"R011 error {OPENAPI}:{_line(api_project, OPENAPI, '"extra": {')} differs from a fresh "
        'generation: "color": { (run `ayintegrity contracts`)',
        f"R011 error {JS}:11 differs from a fresh generation: * @property {{string}} [color] "
        "(run `ayintegrity contracts`)",
    ]
    assert cli(capsys, api_project, "check")[1] == out
    expected = (FIXTURES / "api" / OPENAPI).read_text(encoding="utf-8")
    assert (api_project / OPENAPI).read_text(encoding="utf-8") == expected  # nothing written


def _line(root: Path, rel: str, text: str) -> int:
    """First line containing `text` (where the new sorted key `color` will appear)."""
    lines = (root / rel).read_text(encoding="utf-8").splitlines()
    return next(i for i, line in enumerate(lines, start=1) if text in line)


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-410.1")
@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('openapi_app = "shop.main:create_app"', 'openapi_app = "shop.main:nope"',
         "error: cannot load shop.main:nope: AttributeError"),
        ('openapi_file = "contracts/openapi.json"\n', "",
         "error: tool.ayintegrity.contracts.openapi_file: required for contracts"),
    ],
)  # fmt: skip
def test_contracts_errors_exit_2(
    api_project: Path, capsys: pytest.CaptureFixture[str], old: str, new: str, message: str
) -> None:
    inject(api_project, "pyproject.toml", old, new)
    code, _out, err = cli(capsys, api_project, "contracts")
    assert code == 2
    assert err.startswith(message)


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-520.1", "AYI-FUN-520.2")
def test_routes_and_models_are_in_the_graph(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli(capsys, api_project, "contracts")[0] == 0
    code, out, _err = cli(capsys, api_project, "graph", "--req", "XX-FUN-110")
    assert code == 0
    ids = {m[2]: m[1] for m in re.finditer(r'(n\d+)\W*"([^"]+)"', out)}
    route, create, rename = ids["POST /api/items"], ids["create_item()"], ids["rename()"]
    assert f'{route}{{{{"POST /api/items"}}}}' in out and f"{route} --> {create}" in out
    assert f'{ids["Item"]}[("Item")]' in out  # a model, shown instead of its class
    assert f"{rename} == writes ==> {ids['Named.name']}" in out
    cli(capsys, api_project, "graph")
    data = json.loads((api_project / "docs/graph/graph.json").read_text(encoding="utf-8"))
    routes = {n["id"]: n["attrs"] for n in data["nodes"] if n["kind"] == "http_route"}
    assert routes["http_route:GET /api/items/{item_id}"] == {
        "method": "GET", "path": "/api/items/{item_id}",
        "operation_id": "get_item_api_items__item_id__get",
    }  # fmt: skip
    assert {"source": "http_route:GET /api/health", "kind": "handles",
            "target": "function:shop.main.health", "attrs": {}} in data["edges"]  # fmt: skip
