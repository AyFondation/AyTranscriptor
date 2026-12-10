"""
version: 3
path: tools/ay-integrity/tests/unit/test_architecture.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-100, AYI-TEC-400
Description: package boundaries — the core imports no extractor library; the package
             imports only the standard library, itself and its declared dependencies (base
             and optional extras).
"""

import ast
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import ayintegrity

PACKAGE = Path(ayintegrity.__file__).parent
# `coverage` is not listed: pytest-cov injects it into every subprocess.
EXTRACTOR_LIBS = ("fastapi", "pydantic", "starlette", "tree_sitter", "esprima")
PYPROJECT = PACKAGE.parents[1] / "pyproject.toml"
DECLARED = {
    re.split(r"[<>=\[ ]", dep)[0].replace("-", "_")
    for dep in tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["dependencies"]
}
# Optional extras of the tool (not `test` / `dev`), by import name.
IMPORT_NAMES = {"import_linter": "importlinter"}
EXTRAS = {
    IMPORT_NAMES.get(name, name)
    for extra, deps in tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"][
        "optional-dependencies"
    ].items()
    if extra not in ("test", "dev")
    for dep in deps
    if (name := re.split(r"[<>=\[ ]", dep)[0].replace("-", "_"))
}
ALLOWED_ROOTS = set(sys.stdlib_module_names) | {"ayintegrity"} | DECLARED | EXTRAS


def _imported_roots(path: Path) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
    return roots


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-100.1")
def test_core_import_loads_no_extractor_library() -> None:
    code = (
        "import sys, ayintegrity.cli, ayintegrity.core.requirements;"
        f"print([m for m in {EXTRACTOR_LIBS!r} if m in sys.modules])"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "PYTHONPATH": str(PACKAGE.parent)},
    )
    assert result.stdout.strip() == "[]"


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-400.2")
def test_package_imports_only_stdlib_itself_and_declared_dependencies() -> None:
    assert {"pytest", "coverage"} == DECLARED
    assert {"tree_sitter", "tree_sitter_javascript", "importlinter", "mutmut"} == EXTRAS
    offending = {
        str(path.relative_to(PACKAGE)): sorted(_imported_roots(path) - ALLOWED_ROOTS)
        for path in PACKAGE.rglob("*.py")
    }
    assert {k: v for k, v in offending.items() if v} == {}
