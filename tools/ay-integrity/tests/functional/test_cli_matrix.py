"""
version: 2
path: tools/ay-integrity/tests/functional/test_cli_matrix.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-200, AYI-FUN-250, AYI-TEC-310
Description: `ayintegrity trace` end to end on the `basic` fixture — computed matrix equals the
             expected one stored with the fixture; matrix written; `--check`; gaps exit 1.
"""

from pathlib import Path

import pytest
from tests.helpers import FIXTURES, inject

from ayintegrity.cli import main

MATRIX = "requirements/TRACEABILITY.md"


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = main(list(args))
    out, err = capsys.readouterr()
    return code, out, err


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-200.1", "AYI-TEC-310.1")
def test_computed_matrix_equals_the_expected_one(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / MATRIX).unlink()
    code, out, err = run(capsys, "--root", str(project), "trace")
    assert (code, out, err.strip()) == (0, "", "0 error(s), 0 warning(s)")
    expected = (FIXTURES / "basic" / MATRIX).read_text(encoding="utf-8")
    assert (project / MATRIX).read_text(encoding="utf-8") == expected


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-250.3")
def test_unchanged_matrix_is_not_rewritten(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = project / MATRIX
    before = path.stat().st_mtime_ns
    assert run(capsys, "--root", str(project), "trace")[0] == 0
    assert path.stat().st_mtime_ns == before


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-250.4")
def test_check_passes_on_an_up_to_date_matrix(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(capsys, "--root", str(project), "trace", "--check")[0] == 0


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-250.4", "AYI-FUN-840.1")
def test_check_fails_on_a_stale_or_missing_matrix_without_writing(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inject(project, "tests/test_demo.py", '    @pytest.mark.req("XX-TEC-100.1")\n', "")
    inject(
        project,
        "pyproject.toml",
        "[tool.ayintegrity.trace]\n",
        '[tool.ayintegrity.rules]\nT011 = "warning"\n\n[tool.ayintegrity.trace]\n',
    )
    stale = (project / MATRIX).read_text(encoding="utf-8")
    code, out, _err = run(capsys, "--root", str(project), "trace", "--check")
    assert code == 1
    assert f"T050 error {MATRIX}:1 matrix differs from a fresh one: run `trace`" in out.splitlines()
    assert (project / MATRIX).read_text(encoding="utf-8") == stale

    (project / MATRIX).unlink()
    assert run(capsys, "--root", str(project), "trace", "--check")[0] == 1
    assert not (project / MATRIX).exists()

    assert run(capsys, "--root", str(project), "trace")[0] == 0  # T011 lowered to a warning
    assert run(capsys, "--root", str(project), "trace", "--check")[0] == 0


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-200.1", "AYI-FUN-840.1")
def test_gaps_fail_the_gate(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inject(project, "src/demo.py", "    Requirements: XX-TEC-100\n", "")
    code, out, err = run(capsys, "--root", str(project), "trace")
    assert code == 1
    assert out.splitlines() == [
        "T010 error requirements/technical/TEC-100-demo.md:4 XX-TEC-100 (must) is not "
        "implemented: no code references it or a descendant",
        "T020 error src/demo.py:22 public class Layers without requirement reference",
        "T020 error src/demo.py:27 public method Layers.check without requirement reference",
    ]
    assert err.strip() == "3 error(s), 0 warning(s)"
    assert "| XX-TEC-100 | Demo architecture | approved | must | ❌ |" in (
        (project / MATRIX).read_text(encoding="utf-8")
    )


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-100.1")
def test_format_only_does_not_trace_nor_write(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inject(project, "src/demo.py", "    Requirements: XX-TEC-100\n", "")
    (project / MATRIX).unlink()
    assert run(capsys, "--root", str(project), "trace", "--format-only")[0] == 0
    assert not (project / MATRIX).exists()
