"""
version: 1
path: tools/ay-integrity/tests/integration/test_ci_workflow.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-300, AYI-TEC-330, AYI-TEC-420
Description: the GitHub Actions workflow of the tool runs its static analysis and its own
             gates on every supported Python version, and is valid for actionlint. The
             workflow lives at the root of the hosting repository (GitHub reads only
             `.github/workflows/` there); these tests find it by walking up from the tool.
"""

import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

TOOL = Path(__file__).parents[2]
WORKFLOW = Path(".github/workflows/ay-integrity.yml")


def repository() -> Path:
    for folder in TOOL.parents:
        if (folder / WORKFLOW).is_file():
            return folder
    pytest.fail(f"{WORKFLOW} not found above {TOOL}")


def job() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((repository() / WORKFLOW).read_text(encoding="utf-8"))
    gates: dict[str, Any] = data["jobs"]["gates"]
    return gates


def commands() -> list[str]:
    """Every shell line of the job, in order."""
    lines: list[str] = []
    for step in job()["steps"]:
        lines += [line.strip() for line in step.get("run", "").splitlines() if line.strip()]
    return lines


def position(prefix: str) -> int:
    found = [i for i, line in enumerate(commands()) if line.startswith(prefix)]
    assert found, f"no step runs `{prefix}`"
    return found[0]


@pytest.mark.integration
@pytest.mark.static
@pytest.mark.req("AYI-TEC-420.1")
def test_the_tests_run_on_python_3_12_and_3_13() -> None:
    gates = job()
    assert gates["strategy"]["matrix"]["python"] == ["3.12", "3.13"]
    setup = next(s for s in gates["steps"] if s.get("uses", "").startswith("actions/setup-python"))
    assert setup["with"]["python-version"] == "${{ matrix.python }}"
    project = tomllib.loads((TOOL / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["requires-python"] == ">=3.12"  # the oldest version of the matrix
    position("python -m pytest")


@pytest.mark.integration
@pytest.mark.static
@pytest.mark.req("AYI-TEC-330.1")
def test_ruff_and_strict_mypy_run_on_the_code_and_the_tests() -> None:
    position("python -m ruff check .")
    position("python -m ruff format --check .")
    position("python -m mypy src tests")
    config = tomllib.loads((TOOL / "pyproject.toml").read_text(encoding="utf-8"))["tool"]
    assert config["mypy"]["strict"] is True


@pytest.mark.integration
@pytest.mark.static
@pytest.mark.req("AYI-TEC-300.1")
def test_the_four_gates_run_in_order_on_the_tool_with_its_whole_toolchain() -> None:
    gates = job()
    tool = TOOL.relative_to(repository()).as_posix()
    assert gates["defaults"]["run"]["working-directory"] == tool
    order = [
        position("ayintegrity check"),
        position("python -m pytest"),
        position("ayintegrity trace --check"),
        position("ayintegrity report"),
    ]
    assert order == sorted(order)
    assert position('python -m pip install -e ".[dev]"') < position("for c in dot tsc") < order[0]
    assert position("python -m playwright install --with-deps chromium") < order[1]


@pytest.mark.integration
@pytest.mark.static
@pytest.mark.req("AYI-TEC-300.1")
@pytest.mark.skipif(shutil.which("actionlint") is None, reason="actionlint not installed")
def test_the_workflow_is_valid_for_actionlint() -> None:
    run = subprocess.run(
        ["actionlint", WORKFLOW.as_posix()],
        cwd=repository(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 0, run.stdout + run.stderr
