"""
version: 4
path: tools/ay-integrity/tests/integration/test_plugin.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-300, AYI-FUN-310, AYI-FUN-320, AYI-FUN-350, AYI-FUN-220, AYI-FUN-620
Description: the pytest plugin on the `basic` fixture, run in-process through `pytester` —
             test-run file, markers (static included), per-test coverage (own and
             pytest-cov, threads), outcomes, partial runs.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from tests.helpers import inject, run_pytest_inprocess, write

RUN_FILE = ".ayintegrity/test-run.json"
Runner = Callable[..., pytest.RunResult]


@pytest.fixture
def inproc(pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch, project: Path) -> Runner:
    """Run pytest in-process in the fixture project copy."""

    def runner(*args: str) -> pytest.RunResult:
        return run_pytest_inprocess(pytester, monkeypatch, project, *args)

    return runner


def _run(project: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((project / RUN_FILE).read_text(encoding="utf-8"))
    return data


def _tests(project: Path) -> dict[str, dict[str, Any]]:
    return {t["nodeid"]: t for t in _run(project)["tests"]}


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-300.1", "AYI-FUN-310.1")
def test_plain_pytest_writes_the_test_run(project: Path, inproc: Runner) -> None:
    result = inproc()
    assert result.ret == 0
    assert f"ay-integrity: test run recorded in {RUN_FILE}" in result.stdout.str()
    run = _run(project)
    assert run["schema_version"] == 1 and run["partial_reasons"] == []
    assert _tests(project) == {
        "tests/test_demo.py::TestLayers::test_layers": {
            "nodeid": "tests/test_demo.py::TestLayers::test_layers",
            "levels": ["unit"], "criteria": ["XX-TEC-100.1"], "outcome": "passed",
            "duration": _tests(project)["tests/test_demo.py::TestLayers::test_layers"]["duration"],
            "lines": {"src/demo.py": [29]}, "static": False,
        },
        "tests/test_demo.py::test_answer": {
            "nodeid": "tests/test_demo.py::test_answer",
            "levels": ["unit"], "criteria": ["XX-FUN-110.1", "XX-FUN-110.2"], "outcome": "passed",
            "duration": _tests(project)["tests/test_demo.py::test_answer"]["duration"],
            "lines": {"src/demo.py": [15, 19]}, "static": False,
        },
        "tests/test_end_to_end.py::test_demo_end_to_end": {
            "nodeid": "tests/test_end_to_end.py::test_demo_end_to_end",
            "levels": ["functional"], "criteria": ["XX-FUN-100.1"], "outcome": "passed",
            "duration": _tests(project)["tests/test_end_to_end.py::test_demo_end_to_end"][
                "duration"
            ],
            "lines": {"src/demo.py": [15, 19]}, "static": False,
        },
    }  # fmt: skip
    assert run["files"] == {
        "src/demo.py": {
            "statements": 7, "covered_lines": 7, "branches": 0, "covered_branches": 0,
            "missing": [],
        }
    }  # fmt: skip


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-620.2", "AYI-FUN-310.1")
def test_the_static_marker_is_registered_and_recorded(project: Path, inproc: Runner) -> None:
    write(
        project,
        "tests/test_files.py",
        "import pytest\n\n\n@pytest.mark.unit\n@pytest.mark.static\n"
        '@pytest.mark.req("XX-FUN-100.1")\ndef test_layout() -> None:\n    assert True\n',
    )
    result = inproc("--strict-markers")
    assert result.ret == 0
    statics = {nodeid: t["static"] for nodeid, t in _tests(project).items()}
    assert statics["tests/test_files.py::test_layout"] is True
    assert not statics["tests/test_demo.py::test_answer"]


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-310.1")
def test_markers_without_project_configuration(project: Path, inproc: Runner) -> None:
    inject(project, "pyproject.toml", "[tool.ayintegrity]\n", "[tool.other]\n")
    inject(project, "pyproject.toml", "[tool.ayintegrity.trace]\n", "[tool.other.trace]\n")
    result = inproc("--strict-markers")
    assert result.ret == 0
    assert "ay-integrity: test run recorded" not in result.stdout.str()
    assert not (project / RUN_FILE).exists()


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-320.1")
def test_code_imported_by_a_conftest_is_measured_from_its_first_line(
    project: Path, inproc: Runner
) -> None:
    write(project, "tests/conftest.py", "import demo  # imported before any test\n")
    assert inproc().ret == 0  # own coverage (no pytest-cov): started before the conftests
    files = _run(project)["files"]
    assert files["src/demo.py"]["covered_lines"] == files["src/demo.py"]["statements"] == 7


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-320.1")
def test_branches_and_uncovered_lines_are_measured(project: Path, inproc: Runner) -> None:
    write(
        project,
        "src/branchy.py",
        '"""\nrequirements: XX-FUN-110\n"""\n\n\ndef pick(flag: bool) -> int:\n'
        "    if flag:\n        return 1\n    return 2\n\n\ndef unused() -> int:\n    return 3\n",
    )
    write(
        project,
        "tests/test_branchy.py",
        "import pytest\nfrom branchy import pick\n\n\n@pytest.mark.unit\n"
        '@pytest.mark.req("XX-FUN-110.1")\ndef test_pick() -> None:\n    assert pick(True) == 1\n',
    )
    assert inproc().ret == 0
    assert _run(project)["files"]["src/branchy.py"] == {
        "statements": 6, "covered_lines": 4, "branches": 2, "covered_branches": 1,
        "missing": [9, 13],
    }  # fmt: skip
    assert _tests(project)["tests/test_branchy.py::test_pick"]["lines"] == {
        "src/branchy.py": [7, 8]
    }


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-320.1")
def test_works_with_pytest_cov(project: Path, inproc: Runner) -> None:
    result = inproc("--cov=src", "--cov-branch")
    assert result.ret == 0
    assert "coverage:" in result.stdout.str()  # pytest-cov still reports
    tests = _tests(project)
    assert tests["tests/test_demo.py::test_answer"]["lines"] == {"src/demo.py": [15, 19]}
    assert tests["tests/test_demo.py::TestLayers::test_layers"]["lines"] == {"src/demo.py": [29]}
    assert _run(project)["files"]["src/demo.py"]["covered_lines"] == 7


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-320.2")
def test_code_run_by_a_server_thread_is_attributed_to_the_test(
    project: Path, inproc: Runner
) -> None:
    write(
        project,
        "tests/test_server.py",
        "import threading\n\nimport pytest\nfrom demo import Layers\n\n\n"
        '@pytest.mark.functional\n@pytest.mark.req("XX-TEC-100.1")\n'
        "def test_server_thread() -> None:\n    results = []\n"
        "    server = threading.Thread(target=lambda: results.append(Layers().check()))\n"
        "    server.start()\n    server.join()\n    assert results == [True]\n",
    )
    assert inproc().ret == 0
    assert _tests(project)["tests/test_server.py::test_server_thread"]["lines"] == {
        "src/demo.py": [29]
    }


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-350.1")
def test_outcomes_and_parameter_sets(project: Path, inproc: Runner) -> None:
    write(
        project,
        "tests/test_outcomes.py",
        "import pytest\n\npytestmark = [pytest.mark.unit, pytest.mark.req('XX-FUN-110.1')]\n\n\n"
        "@pytest.fixture\ndef broken() -> None:\n    raise RuntimeError('setup')\n\n\n"
        "def test_fails() -> None:\n    assert False\n\n\n"
        "def test_error(broken: None) -> None:\n    pass\n\n\n"
        "@pytest.mark.skip(reason='later')\ndef test_skipped() -> None:\n    pass\n\n\n"
        "@pytest.mark.xfail(reason='known')\ndef test_xfailed() -> None:\n    assert False\n\n\n"
        "@pytest.mark.xfail(reason='known')\ndef test_xpassed() -> None:\n    pass\n\n\n"
        "@pytest.mark.parametrize('n', [1, 2])\ndef test_param(n: int) -> None:\n    pass\n",
    )
    assert inproc().ret == 1
    outcomes = {
        k.split("::")[1]: v["outcome"] for k, v in _tests(project).items() if "outcomes" in k
    }
    assert outcomes == {
        "test_fails": "failed", "test_error": "error", "test_skipped": "skipped",
        "test_xfailed": "xfailed", "test_xpassed": "xpassed",
        "test_param[1]": "passed", "test_param[2]": "passed",
    }  # fmt: skip


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-350.2")
@pytest.mark.parametrize(
    ("args", "reason"),
    [
        (("-k", "answer"), "-k answer"),
        (("-m", "unit"), "-m unit"),
        (("tests/test_demo.py",), "explicit test paths"),
        (("tests/test_demo.py::test_answer",), "explicit test paths"),
    ],
)
def test_partial_runs_are_flagged(
    project: Path, inproc: Runner, args: tuple[str, ...], reason: str
) -> None:
    result = inproc(*args)
    assert result.ret == 0
    assert reason in _run(project)["partial_reasons"]
    assert "partial run" in result.stdout.str()


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-350.2")
def test_explicit_default_test_path_is_a_full_run(project: Path, inproc: Runner) -> None:
    assert inproc("tests").ret == 0
    assert _run(project)["partial_reasons"] == []


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-350.2")
def test_early_stop_is_flagged(project: Path, inproc: Runner) -> None:
    inject(project, "tests/test_demo.py", 'assert run() == "ok"', "assert False")
    assert inproc("-x").ret == 1
    assert any(r.startswith("stopped after") for r in _run(project)["partial_reasons"])
