"""
version: 2
path: tools/ay-integrity/tests/functional/test_cli_diff.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-260
Description: `ayintegrity trace --diff <git-ref>` on the `basic` fixture committed in a fresh
             git repository — requirements touched by changed functions, file headers, tests and
             new files, the tests to run (descendants and recorded executions included);
             unknown reference and missing repository are setup errors. Reading a unified diff.
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from tests.helpers import inject, write

from ayintegrity.cli import main
from ayintegrity.core.config import load_config
from ayintegrity.core.testrun import TestResult, TestRun, write_testrun
from ayintegrity.trace.diff import parse_diff

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repo(project: Path) -> Path:
    git(project, "init", "--quiet", "--initial-branch=main")
    git(project, "add", ".")
    git(project, "commit", "--quiet", "-m", "base")
    return project


def diff(capsys: pytest.CaptureFixture[str], root: Path, *extra: str) -> dict[str, Any]:
    main(["--root", str(root), "trace", "--diff", "HEAD", "--json", *extra])
    out = capsys.readouterr().out
    data: dict[str, Any] = json.loads(out[out.index('{\n  "ref"') :])
    return data


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-260.2")
def test_no_change_touches_nothing(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = diff(capsys, repo)
    assert (data["files"], data["code"], data["tests"], data["to_run"]) == ([], {}, {}, [])


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-260.2")
def test_changed_function_touches_its_requirement_and_the_tests_to_run(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inject(repo, "src/demo.py", '    return "ok"', '    return "ok!"')  # private helper
    data = diff(capsys, repo)
    assert data["code"] == {"XX-FUN-100": ["src/demo.py::_helper"]}  # inherits the header
    assert data["to_run"] == [  # tests of XX-FUN-100 and of its descendant XX-FUN-110
        "tests/test_demo.py::test_answer",
        "tests/test_end_to_end.py::test_demo_end_to_end",
    ]


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-260.2")
def test_changed_test_and_new_file(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inject(repo, "tests/test_demo.py", "assert Layers().check()", "assert Layers().check() is True")
    write(repo, "src/extra.py", '"""\nrequirements: XX-TEC-100\n"""\n')
    data = diff(capsys, repo)
    assert data["files"] == ["src/extra.py", "tests/test_demo.py"]
    assert data["code"] == {"XX-TEC-100": ["src/extra.py"]}
    assert data["tests"] == {"XX-TEC-100": ["tests/test_demo.py::TestLayers::test_layers"]}
    assert data["to_run"] == ["tests/test_demo.py::TestLayers::test_layers"]


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-260.2")
def test_change_outside_test_functions_reruns_the_whole_file(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inject(
        repo,
        "tests/test_demo.py",
        "pytestmark = pytest.mark.unit",
        "pytestmark = [pytest.mark.unit]",
    )
    data = diff(capsys, repo)
    assert data["to_run"] == [
        "tests/test_demo.py::TestLayers::test_layers",
        "tests/test_demo.py::test_answer",
    ]


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-260.2")
def test_tests_that_ran_a_changed_line_are_to_run(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(repo, ".gitignore", ".ayintegrity/\n")
    git(repo, "add", ".gitignore")
    git(repo, "commit", "--quiet", "-m", "ignore the test run")
    ran = TestResult("tests/test_other.py::test_other[1]", ["unit"], [], "passed", 0.1)
    ran.lines = {"src/demo.py": [19]}  # `_helper`, claimed by no criterion of this test
    write_testrun(load_config(repo), TestRun([], [ran], {}))
    inject(repo, "src/demo.py", '    return "ok"', '    return "ok!"')
    assert "tests/test_other.py::test_other" in diff(capsys, repo)["to_run"]


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-260.2")
def test_text_output(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inject(repo, "src/demo.py", "        return True", "        return bool(1)")
    (repo / "src/ui/app.js").unlink()
    main(["--root", str(repo), "trace", "--diff", "HEAD"])
    out = capsys.readouterr().out
    assert out[out.index("Changes since") :] == (
        "Changes since HEAD: 1 file(s)\n"
        "  deleted  src/ui/app.js\n"
        "Requirements touched (1)\n"
        "  XX-TEC-100  Demo architecture\n"
        "    code  src/demo.py::Layers.check\n"
        "Tests to run (1)\n"
        "  tests/test_demo.py::TestLayers::test_layers\n"
    )


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-260.2")
def test_unknown_reference_and_missing_repository_are_setup_errors(
    repo: Path, project: Path, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    assert main(["--root", str(repo), "trace", "--diff", "no-such-ref"]) == 2
    assert "error: git rev-parse --verify:" in capsys.readouterr().err
    outside = tmp_path / "outside"
    shutil.copytree(repo, outside, ignore=shutil.ignore_patterns(".git"))
    assert main(["--root", str(outside), "trace", "--diff", "HEAD"]) == 2
    assert "not a git repository" in capsys.readouterr().err


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-260.2")
def test_reading_a_unified_diff() -> None:
    text = """diff --git a/a.py b/a.py
--- a/a.py
+++ b/a.py
@@ -3 +3 @@
-x
+y
@@ -10,2 +9,0 @@
-gone
-gone
@@ -20,0 +21,2 @@
+new
+new
--- a/old.py
+++ /dev/null
@@ -1,2 +0,0 @@
"""
    changes = parse_diff(text)
    assert changes.lines == {"a.py": {3, 9, 21, 22}}
    assert changes.deleted == ["old.py"]
