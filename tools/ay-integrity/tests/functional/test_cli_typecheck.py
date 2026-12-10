"""
version: 1
path: tools/ay-integrity/tests/functional/test_cli_typecheck.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-450
Description: `ayintegrity check` UI type gate (R010) on the `api` fixture with its `ui`
             component type-checked — typed UI clean without any `tsconfig.json`; unknown
             fields (direct and inside `.map` / `.filter` callbacks) reported with file, line
             and message; missing or broken TypeScript installation is a setup error.
"""

import os
import shutil
from pathlib import Path

import pytest
from tests.helpers import write

from ayintegrity.cli import main

TSC = shutil.which("tsc")
needs_tsc = pytest.mark.skipif(TSC is None, reason="TypeScript compiler `tsc` not installed")
UI_COMPONENT = '\n[tool.ayintegrity.components.ui]\npaths = ["ui"]\ntypecheck_js = true\n'
NAMES = """
/** @param {import("./contracts.js").ItemList} list */
export function names(list) {
  const shown = list.items.filter((item) => item.visible).map((item) => item.nme);
  return shown.concat([String(list.totl)]);
}
"""


def typed(root: Path) -> Path:
    config = root / "pyproject.toml"
    config.write_text(config.read_text(encoding="utf-8") + UI_COMPONENT, encoding="utf-8")
    return root


def check(capsys: pytest.CaptureFixture[str], root: Path) -> tuple[int, list[str], str]:
    code = main(["--root", str(root), "check"])
    out, err = capsys.readouterr()
    return code, [line for line in out.splitlines() if line.startswith("R010")], err


def files(root: Path) -> set[str]:
    return {
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if ".ayintegrity" not in p.parts and "__pycache__" not in p.parts
    }


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-450.3")
@needs_tsc
def test_typed_ui_passes_without_a_tsconfig_and_nothing_is_written(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = typed(api_project)
    before = files(root)
    assert not any(name.endswith("tsconfig.json") for name in before)
    assert check(capsys, root) == (0, [], "0 error(s), 0 warning(s)\n")
    assert files(root) == before


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-450.1")
@needs_tsc
def test_unknown_fields_are_reported_with_file_line_and_message(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = typed(api_project)
    view = (root / "ui/view.js").read_text(encoding="utf-8")
    write(root, "ui/view.js", view + NAMES)
    lines = (root / "ui/view.js").read_text(encoding="utf-8").splitlines()
    line = next(i for i, text in enumerate(lines, 1) if ".filter(" in text)
    code, findings, _err = check(capsys, root)
    assert code == 1
    assert findings == [
        f"R010 error ui/view.js:{line} Property 'nme' does not exist on type 'Item'. "
        "Did you mean 'name'? (TS2551)",
        f"R010 error ui/view.js:{line} Property 'visible' does not exist on type 'Item'. (TS2339)",
        f"R010 error ui/view.js:{line + 1} Property 'totl' does not exist on type 'ItemList'. "
        "Did you mean 'total'? (TS2551)",
    ]


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-450.2")
def test_missing_typescript_is_a_setup_error(
    api_project: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    root = typed(api_project)
    empty = tmp_path / "bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    code, findings, err = check(capsys, root)
    assert (code, findings) == (2, [])
    assert err == (
        "error: the UI type check (R010) needs `tsc`: install Node.js and the TypeScript "
        "compiler: npm install -g typescript\n"
    )


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-450.2")
def test_a_compiler_that_cannot_run_is_a_setup_error(
    api_project: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    root = typed(api_project)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "tsc"  # `tsc` installed, but Node.js missing
    fake.write_text("#!/bin/sh\necho 'env: node: No such file or directory' >&2\nexit 127\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}/bin")
    code, findings, err = check(capsys, root)
    assert (code, findings) == (2, [])
    assert err == ("error: the TypeScript compiler failed: env: node: No such file or directory\n")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-450.2")
def test_a_compiler_that_is_not_a_program_is_a_setup_error(
    api_project: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    root = typed(api_project)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "tsc"  # executable bit, but neither a binary nor a script
    fake.write_bytes(b"\x00\x01not a program")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir))
    code, findings, err = check(capsys, root)
    assert (code, findings) == (2, [])
    assert err.startswith("error: the TypeScript compiler could not run (")
    assert err.endswith(
        "): install Node.js and the TypeScript compiler: npm install -g typescript\n"
    )
