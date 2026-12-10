"""
version: 1
path: tools/ay-integrity/tests/integration/test_performance.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-160, AYI-TEC-320
Description: the tool's own quality settings and speed — the coverage gate of the tool's
             component is 90 % (static); `check` (without `tsc`: layers, API client) and
             `trace --format-only` on a generated project of 20 000 lines stay under 5 s.
"""

import time
import tomllib
from pathlib import Path

import pytest
from tests.helpers import copy_fixture, write

from ayintegrity.cli import main

TOOL = Path(__file__).resolve().parents[2]
LIMIT_S = 5.0
MODEL = '''"""
requirements: XX-FUN-100
"""


def base(value: int) -> int:
    """Base.

    Requirements: XX-FUN-100
    """
    return value
'''


@pytest.mark.unit
@pytest.mark.static
@pytest.mark.req("AYI-TEC-320.1")
def test_the_tool_gates_its_own_coverage_at_90() -> None:
    config = tomllib.loads((TOOL / "pyproject.toml").read_text(encoding="utf-8"))
    components = config["tool"]["ayintegrity"]["components"]
    assert {name: (c["paths"], c["coverage_min"]) for name, c in components.items()} == {
        "tool": (["src/ayintegrity"], 90)
    }


def _python_module(index: int) -> str:
    body = [f'"""\nrequirements: XX-FUN-100\n"""\n\nfrom shop.models import m{index % 5}\n']
    for k in range(24):
        body.append(
            f"\n\ndef f{index}_{k}(value: int) -> int:\n"
            f'    """Step {k}.\n\n    Requirements: XX-FUN-110\n    """\n'
            f"    return m{index % 5}.base(value) + {k}\n"
        )
    return "".join(body)


def _js_module(index: int) -> str:
    functions = [
        f"/**\n * @requirements XX-FUN-110\n * @param {{number}} value\n */\n"
        f"export function g{index}_{k}(value) {{\n  return value + {k};\n}}\n"
        for k in range(25)
    ]
    return "\n".join(functions)


@pytest.fixture
def big_project(tmp_path: Path) -> Path:
    root = copy_fixture("api", tmp_path)
    for index in range(5):
        write(root, f"shop/models/m{index}.py", MODEL)
    for index in range(80):
        write(root, f"shop/services/s{index}.py", _python_module(index))
    for index in range(40):
        write(root, f"ui/m{index}.js", _js_module(index))
    config = root / "pyproject.toml"
    text = config.read_text(encoding="utf-8").replace('openapi_app = "shop.main:create_app"\n', "")
    config.write_text(text, encoding="utf-8")
    return root


@pytest.mark.integration
@pytest.mark.req("AYI-TEC-160.1")
def test_static_commands_are_fast_on_20000_lines(
    big_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lines = sum(
        len(p.read_text(encoding="utf-8").splitlines())
        for p in big_project.rglob("*")
        if p.suffix in (".py", ".js")
    )
    assert lines >= 20_000
    for args in (["check"], ["trace", "--format-only"]):
        start = time.perf_counter()
        code = main(["--root", str(big_project), *args])
        elapsed = time.perf_counter() - start
        out, err = capsys.readouterr()
        assert code == 0, out + err
        assert elapsed < LIMIT_S, f"{args[0]}: {elapsed:.2f} s"
