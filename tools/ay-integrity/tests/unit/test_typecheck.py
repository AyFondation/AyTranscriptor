"""
version: 1
path: tools/ay-integrity/tests/unit/test_typecheck.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-450
Description: the UI type check without the compiler — generated configuration (files and
             directories of the checked components only, strict JavaScript checking) and the
             reading of compiler output (continuation lines, files outside the project).
"""

from pathlib import Path

import pytest

from ayintegrity.contracts.typecheck import compiler_config, parse_output
from ayintegrity.core.config import load_config

COMPONENTS = """
[tool.ayintegrity.components.ui]
paths = ["ui", "web/boot.mjs"]
typecheck_js = true

[tool.ayintegrity.components.legacy]
paths = ["old"]
"""
OUTPUT = """\
ui/view.js(4,7): error TS2322: Type 'number' is not assignable to type 'string'.
  The expected type comes from property 'name' which is declared here.
../shared/x.js(1,1): error TS2304: Cannot find name 'missing'.
Found 2 errors.
"""


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-450.3")
def test_generated_configuration_lists_only_the_checked_components(api_project: Path) -> None:
    config_file = api_project / "pyproject.toml"
    config_file.write_text(config_file.read_text(encoding="utf-8") + COMPONENTS, "utf-8")
    generated = compiler_config(load_config(api_project))
    root = api_project.resolve().as_posix()
    assert generated["include"] == [
        f"{root}/ui/**/*.js",
        f"{root}/ui/**/*.mjs",
        f"{root}/web/boot.mjs",
    ]
    options = generated["compilerOptions"]
    assert isinstance(options, dict)
    assert (options["checkJs"], options["strict"], options["noEmit"]) == (True, True, True)


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-450.1")
def test_compiler_output_becomes_r010_findings(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    assert [f.format() for f in parse_output(root, OUTPUT)] == [
        "R010 error ../shared/x.js:1 Cannot find name 'missing'. (TS2304)",
        "R010 error ui/view.js:4 Type 'number' is not assignable to type 'string'. (TS2322) "
        "The expected type comes from property 'name' which is declared here.",
    ]
