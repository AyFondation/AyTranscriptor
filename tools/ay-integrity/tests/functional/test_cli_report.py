"""
version: 3
path: tools/ay-integrity/tests/functional/test_cli_report.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-600, AYI-FUN-650, AYI-FUN-310, AYI-FUN-350, AYI-FUN-660
Description: `ayintegrity report` after a real pytest run of the `basic` fixture — one injected
             defect per gate (and none on the clean fixture), partial runs, outputs, exit codes,
             badge data.
"""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from tests.helpers import FUN_FILE, inject, run_pytest, write

from ayintegrity.cli import main

REPORT = ".ayintegrity/report.md"


def report(capsys: pytest.CaptureFixture[str], project: Path, *args: str) -> tuple[int, str, str]:
    code = main(["--root", str(project), "report", *args])
    out, err = capsys.readouterr()
    return code, out, err


def _findings(out: str) -> list[str]:
    return [line for line in out.splitlines() if line[:1] in "RT" and line[1:4].isdigit()]


def _failing_test(project: Path) -> None:
    write(
        project,
        "tests/test_fail.py",
        "import pytest\nfrom demo import run\n\n\n@pytest.mark.unit\n"
        '@pytest.mark.req("XX-FUN-110.1")\ndef test_fail() -> None:\n    assert run() == "ko"\n',
    )


def _no_functional_test(project: Path) -> None:
    inject(project, "tests/test_end_to_end.py", "@pytest.mark.functional", "@pytest.mark.unit")


def _wrong_code(project: Path) -> None:
    write(
        project,
        "tests/test_wrong.py",
        "import pytest\nfrom demo import run\n\n\n@pytest.mark.unit\n"
        '@pytest.mark.req("XX-TEC-100.1")\ndef test_wrong() -> None:\n    assert run() == "ok"\n',
    )


def _incidental(project: Path) -> None:
    inject(
        project,
        "src/demo.py",
        "    return _helper()\n",
        '    return _helper() if audit() else ""\n',
    )
    with (project / "src/demo.py").open("a", encoding="utf-8") as handle:
        handle.write(
            '\n\ndef audit() -> bool:\n    """Requirements: XX-TEC-100"""\n    return True\n'
        )


def _below_threshold(project: Path) -> None:
    inject(
        project,
        "pyproject.toml",
        "[tool.ayintegrity.trace]\n",
        '[tool.ayintegrity.components.server]\npaths = ["src"]\ncoverage_min = 100\n\n'
        "[tool.ayintegrity.trace]\n",
    )
    with (project / "src/demo.py").open("a", encoding="utf-8") as handle:
        handle.write('\n\ndef spare() -> int:\n    """Requirements: XX-FUN-110"""\n    return 1\n')


def _no_level(project: Path) -> None:
    write(
        project,
        "tests/test_nolevel.py",
        "import pytest\nfrom demo import run\n\n\n"
        '@pytest.mark.req("XX-FUN-110.1")\ndef test_nolevel() -> None:\n    assert run() == "ok"\n',
    )


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-600.1", "AYI-FUN-650.2")
def test_clean_fixture_has_no_gate_finding(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_pytest(project).returncode == 0
    code, out, err = report(capsys, project)
    assert (code, _findings(out), err.strip()) == (0, [], "0 error(s), 0 warning(s)")
    assert (project / REPORT).is_file()


@pytest.mark.functional
@pytest.mark.req(
    "AYI-FUN-600.1", "AYI-FUN-610.1", "AYI-FUN-620.1", "AYI-FUN-630.1", "AYI-FUN-640.2",
    "AYI-FUN-310.2", "AYI-FUN-650.2",
)  # fmt: skip
@pytest.mark.parametrize(
    ("defect", "exit_code", "expected"),
    [
        (_failing_test, 1, [
            f"T012 error {FUN_FILE}:21 XX-FUN-110.1: failing tests/test_fail.py::test_fail",
        ]),
        (_no_functional_test, 1, [
            f"T013 error {FUN_FILE}:4 XX-FUN-100: no functional test of it or a descendant",
        ]),
        (_wrong_code, 1, [
            "T030 error tests/test_wrong.py:5 tests/test_wrong.py::test_wrong claims XX-TEC-100 "
            "but executes no code of it or a descendant",
        ]),
        (_incidental, 0, [
            "T031 warning src/demo.py:32 src/demo.py::audit (XX-TEC-100) is executed only by "
            "tests of other requirements: tests/test_demo.py::test_answer, "
            "tests/test_end_to_end.py::test_demo_end_to_end",
        ]),
        (_below_threshold, 1, [
            "T040 error src:1 component server: 88.9 % < 100 % (lines + branches); "
            "most uncovered: XX-FUN-110 (1 lines)",
        ]),
        (_no_level, 1, [
            "T041 error tests/test_nolevel.py:5 tests/test_nolevel.py::test_nolevel: "
            "0 level markers (none), expected exactly one",
        ]),
    ],
)  # fmt: skip
def test_each_gate_comes_from_its_injected_defect(
    project: Path,
    capsys: pytest.CaptureFixture[str],
    defect: Callable[[Path], None],
    exit_code: int,
    expected: list[str],
) -> None:
    defect(project)
    run_pytest(project)
    code, out, _err = report(capsys, project)
    assert _findings(out) == expected
    assert code == exit_code


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-350.2")
def test_partial_run_is_refused_unless_allowed(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_pytest(project, "-k", "answer").returncode == 0
    code, _out, err = report(capsys, project)
    assert code == 2
    assert "partial test run (-k answer" in err and "--allow-partial" in err
    code, out, _err = report(capsys, project, "--allow-partial")
    assert code == 1  # only the unit test ran: no functional test (T013)
    assert "partial test run: -k answer" in out


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-650.2")
def test_missing_test_run_exits_2(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _out, err = report(capsys, project)
    assert code == 2
    assert "no .ayintegrity/test-run.json: run pytest first" in err


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-650.1")
def test_text_markdown_and_req_filter(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_pytest(project).returncode == 0
    code, out, _err = report(capsys, project, "--req", "XX-TEC-100", "--output", "out/r.md")
    assert code == 0
    assert out.splitlines() == [
        "Components",
        "  no component configured: coverage gates (T040) not applied",
        "",
        "XX-TEC-100 — Demo architecture ✅",
        "  XX-TEC-100.1 Layers are respected.",
        "    tests/test_demo.py::TestLayers::test_layers — unit, passed",
        "  code",
        "    src/demo.py::Layers.check — own tests",
    ]
    markdown = (project / "out/r.md").read_text(encoding="utf-8")
    assert markdown.startswith("<!-- GENERATED by `ayintegrity report`")
    assert "## XX-TEC-100 — Demo architecture ✅" in markdown
    assert "- src/demo.py::Layers.check — own tests" in markdown
    assert "XX-FUN-110" not in markdown
    assert not (project / REPORT).exists()


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-650.1", "AYI-FUN-840.2")
def test_json_findings(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _no_functional_test(project)
    run_pytest(project)
    code, out, _err = report(capsys, project, "--json")
    assert code == 1
    assert [f["code"] for f in json.loads(out)] == ["T013"]


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-250.1", "AYI-FUN-220.1", "AYI-FUN-300.1")
def test_trace_uses_the_recorded_results(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _failing_test(project)
    write(
        project,
        "tests/test_param.py",
        "import pytest\n\n\n@pytest.mark.unit\n@pytest.mark.req('XX-TEC-100.1')\n"
        "@pytest.mark.parametrize('n', [1, 2])\ndef test_param(n: int) -> None:\n    pass\n",
    )
    run_pytest(project)
    assert main(["--root", str(project), "trace"]) == 0
    capsys.readouterr()
    matrix = (project / "requirements/TRACEABILITY.md").read_text(encoding="utf-8")
    assert "Test results: last test run, 6 test cases." in matrix
    assert "| ↳ XX-FUN-110.1 | First criterion continued on a second line. | | | ⚠ |" in matrix
    assert "`tests/test_fail.py::test_fail` (unit, failed)" in matrix
    assert "`tests/test_param.py::test_param` (unit, 2 passed)" in matrix
    assert "| XX-FUN-110 | Multi-line requirement | approved | should | ⚠ |" in matrix


def _badges(project: Path) -> dict[str, dict[str, object]]:
    return {
        f.name: json.loads(f.read_text(encoding="utf-8"))
        for f in sorted((project / "badges").iterdir())
    }


def _component(project: Path, minimum: int) -> None:
    inject(
        project,
        "pyproject.toml",
        "[tool.ayintegrity.trace]\n",
        f'[tool.ayintegrity.components.server]\npaths = ["src"]\ncoverage_min = {minimum}\n\n'
        "[tool.ayintegrity.trace]\n",
    )


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-660.1", "AYI-FUN-660.2", "AYI-FUN-660.3", "AYI-FUN-660.4")
def test_badges_of_a_clean_run(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _component(project, 50)
    run_pytest(project)
    plain, _out, _err = report(capsys, project)
    code, _out, _err = report(capsys, project, "--badges", "badges")
    assert code == plain == 0  # --badges never changes the exit code
    assert _badges(project) == {
        "coverage-server.json": {
            "schemaVersion": 1,
            "label": "coverage server",
            "message": "100.0 %",
            "color": "green",
        },
        "gates.json": {
            "schemaVersion": 1,
            "label": "ay-integrity",
            "message": "passing",
            "color": "green",
        },
        "requirements.json": {
            "schemaVersion": 1,
            "label": "requirements",
            "message": "100 % verified",
            "color": "green",
        },
    }


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-660.1", "AYI-FUN-660.2", "AYI-FUN-660.3", "AYI-FUN-660.4")
def test_badges_of_a_failing_run(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _component(project, 100)
    with (project / "src/demo.py").open("a", encoding="utf-8") as handle:
        handle.write('\n\ndef spare() -> int:\n    """Requirements: XX-FUN-110"""\n    return 1\n')
    inject(project, "tests/test_demo.py", '@pytest.mark.req("XX-TEC-100.1")', "")
    run_pytest(project)
    plain, out, _err = report(capsys, project)
    errors = [f for f in _findings(out) if f.split()[1] == "error"]
    code, _out, _err = report(capsys, project, "--badges", "badges")
    assert code == plain == 1
    badges = _badges(project)
    assert badges["coverage-server.json"]["color"] == "red"
    assert badges["gates.json"] == {
        "schemaVersion": 1,
        "label": "ay-integrity",
        "message": f"{len(errors)} errors",
        "color": "red",
    }
    assert errors
    assert badges["requirements.json"] == {  # XX-TEC-100 lost its test: 1 of the 2 `must`
        "schemaVersion": 1,
        "label": "requirements",
        "message": "50 % verified",
        "color": "red",
    }
