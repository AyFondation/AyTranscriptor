"""
version: 3
path: tools/ay-integrity/tests/functional/test_cli_layers.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-700, AYI-TEC-110, AYI-TEC-410
Description: `ayintegrity check` layer gate (R020) on the `api` fixture — upward imports
             reported at the importer's line, allowed imports silent, siblings syntax, no
             import-linter configuration in the project; the tool's own layers; base install
             without the optional dependencies (made unimportable).
"""

import sys
from pathlib import Path

import pytest
from tests.helpers import inject

from ayintegrity.cli import main

TOOL_ROOT = Path(__file__).parents[2]
LAYERS = '"shop" = ["main", "api", "services", "models"]'
MODELS_IMPORTS = "from pydantic import BaseModel\n"


def cli(capsys: pytest.CaptureFixture[str], root: Path, *args: str) -> tuple[int, str, str]:
    code = main(["--root", str(root), *args])
    out, err = capsys.readouterr()
    return code, out, err


def r020(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("R020")]


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-700.1")
def test_an_upward_import_is_reported_with_importer_imported_and_line(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _err = cli(capsys, api_project, "check")
    assert (code, r020(out)) == (0, [])  # main → api → services → models: all allowed
    inject(
        api_project,
        "shop/models.py",
        MODELS_IMPORTS,
        MODELS_IMPORTS + "\nfrom shop import services\n",
    )
    line = (api_project / "shop/models.py").read_text(encoding="utf-8").splitlines().index(
        "from shop import services"
    ) + 1
    code, out, _err = cli(capsys, api_project, "check")
    assert (code, r020(out)) == (
        1,
        [
            f"R020 error shop/models.py:{line} shop.models imports shop.services, "
            "against the layer order of 'shop'"
        ],
    )


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-700.1")
def test_an_indirect_upward_import_names_the_chain(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (api_project / "shop/helpers.py").write_text("from shop import main\n", encoding="utf-8")
    inject(
        api_project,
        "shop/models.py",
        MODELS_IMPORTS,
        MODELS_IMPORTS + "\nfrom shop import helpers\n",
    )
    code, out, _err = cli(capsys, api_project, "check")
    assert code == 1
    assert any(
        "shop.models reaches shop.main through shop.models → shop.helpers → shop.main" in line
        for line in r020(out)
    ), out


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-700.2")
def test_the_contract_comes_from_the_layers_table_only(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert not (api_project / ".importlinter").exists()
    assert "importlinter" not in (api_project / "pyproject.toml").read_text(encoding="utf-8")
    inject(
        api_project,
        "shop/services.py",
        "from shop.models",
        "from shop import api\nfrom shop.models",
    )
    inject(api_project, "pyproject.toml", LAYERS, '"shop" = ["main", "api : services", "models"]')
    code, out, _err = cli(capsys, api_project, "check")
    assert (code, r020(out)) == (0, [])  # `:` siblings may import each other
    inject(api_project, "pyproject.toml", '"api : services"', '"api | services"')
    code, out, _err = cli(capsys, api_project, "check")
    assert code == 1
    assert r020(out) == [  # `|` siblings are independent: neither may import the other
        "R020 error shop/api.py:11 shop.api imports shop.services, "
        "against the layer order of 'shop'",
        "R020 error shop/services.py:9 shop.services imports shop.api, "
        "against the layer order of 'shop'",
    ]


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-700.2")
def test_without_a_layers_table_no_layer_is_checked(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert "[tool.ayintegrity.layers]" not in (project / "pyproject.toml").read_text("utf-8")
    code, out, _err = cli(capsys, project, "check")
    assert (code, r020(out)) == (0, [])


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-700.2")
def test_a_layers_entry_naming_an_unknown_package_is_a_configuration_error(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inject(api_project, "pyproject.toml", LAYERS, '"nowhere" = ["a", "b"]')
    code, _out, err = cli(capsys, api_project, "check")
    assert code == 2
    assert "package 'nowhere' not found" in err
    inject(api_project, "pyproject.toml", '"nowhere" = ["a", "b"]', '"shop" = ["main", "missing"]')
    code, _out, err = cli(capsys, api_project, "check")
    assert code == 2
    assert err.startswith("error: layer check failed:")


@pytest.mark.functional
@pytest.mark.req("AYI-TEC-110.1")
def test_the_tool_respects_its_own_layers(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _err = cli(capsys, TOOL_ROOT, "check")
    assert (code, r020(out)) == (0, [])


@pytest.mark.functional
@pytest.mark.req("AYI-TEC-410.1")
def test_without_the_optional_dependencies_trace_works_and_check_names_the_extra(
    api_project: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    js_modules = ("tree_sitter", "tree_sitter_javascript")
    originals = {name: sys.modules.get(name) for name in js_modules}
    for name in ("importlinter", *js_modules, "mutmut"):
        monkeypatch.setitem(sys.modules, name, None)  # `import` fails, `find_spec` gives None
    code, _out, err = cli(capsys, api_project, "trace", "--format-only")
    assert code == 0, err
    code, out, err = cli(capsys, api_project, "trace")  # JS references read as text
    assert code == 1  # the fixture's gaps (no tests), not a setup error
    assert "optional dependencies" not in err
    assert "ui/" not in out + err  # every UI function found with its references
    code, _out, err = cli(capsys, api_project, "check")
    assert (code, err) == (
        2,
        "error: the API client checks (R001-R004) needs the optional dependencies 'js': "
        "pip install 'ay-integrity[js]'\n",
    )
    code, _out, err = cli(capsys, api_project, "graph")
    assert (code, err) == (
        2,
        "error: the JavaScript graph (AYI-FUN-530) needs the optional dependencies 'js': "
        "pip install 'ay-integrity[js]'\n",
    )
    for name, module in originals.items():  # `js` installed, `layers` still missing
        if module is None:
            monkeypatch.delitem(sys.modules, name)
        else:
            monkeypatch.setitem(sys.modules, name, module)
    code, _out, err = cli(capsys, api_project, "check")
    assert code == 2
    assert err == (
        "error: the layer check (R020) needs the optional dependencies 'layers': "
        "pip install 'ay-integrity[layers]'\n"
    )
    config = api_project / "pyproject.toml"
    config.write_text(
        config.read_text(encoding="utf-8") + '\n[tool.ayintegrity.mutation]\npaths = ["shop"]\n',
        encoding="utf-8",
    )
    code, _out, err = cli(capsys, api_project, "mutation")
    assert (code, err) == (
        2,
        "error: mutation testing (AYI-FUN-900) needs the optional dependencies 'mutation': "
        "pip install 'ay-integrity[mutation]'\n",
    )
