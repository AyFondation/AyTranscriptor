"""
version: 5
path: tools/ay-integrity/tests/helpers.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-310, AYI-FUN-300
Description: fixture projects — copy a clean base to a temporary directory, inject defects.
"""

import os
import shutil
import subprocess
import sys
from importlib.metadata import entry_points
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
SRC = Path(__file__).parents[1] / "src"
FUN_FILE = "requirements/functional/FUN-100-demo.md"
TEC_FILE = "requirements/technical/TEC-100-demo.md"
# Installed (pip install -e): pytest loads the plugin itself; `-p` would register it twice.
PLUGIN = (
    []
    if entry_points(group="pytest11", name="ayintegrity")
    else ["-p", "ayintegrity.pytest_plugin"]
)


def copy_fixture(name: str, destination: Path) -> Path:
    """Copy fixture `name` into `destination`/name and return its root.

    Requirements: AYI-TEC-310
    """
    target = destination / name
    shutil.copytree(FIXTURES / name, target)
    return target


def inject(root: Path, rel: str, old: str, new: str) -> None:
    """Replace exactly one occurrence of `old` by `new` in a fixture file.

    Requirements: AYI-TEC-310
    """
    path = root / rel
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{old!r} must occur once in {rel}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def write(root: Path, rel: str, text: str) -> Path:
    """Create or replace a file of a fixture copy (parents created).

    Requirements: AYI-TEC-310
    """
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def run_pytest(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run pytest with the ay-integrity plugin in a fixture project (separate process).

    The variables through which an outer pytest-cov measures subprocesses are dropped: the
    plugin starts its own measurement, and the outer data could not be combined.

    Requirements: AYI-TEC-310, AYI-FUN-300
    """
    env = {k: v for k, v in os.environ.items() if not k.startswith("COV_CORE")}
    env["PYTHONPATH"] = str(SRC)
    command = [sys.executable, "-m", "pytest", *PLUGIN]
    command += ["-p", "no:cacheprovider", "-p", "no:asyncio", *args]
    return subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, check=False)


def run_pytest_inprocess(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch, root: Path, *args: str
) -> pytest.RunResult:
    """Run pytest with the ay-integrity plugin in this process, in a fixture project.

    pytest-playwright is disabled: its soft-assertion scope cannot be nested in this run.

    Requirements: AYI-TEC-310, AYI-FUN-300
    """
    monkeypatch.chdir(root)
    return pytester.runpytest_inprocess(
        *PLUGIN, "-p", "no:cacheprovider", "-p", "no:asyncio", "-p", "no:playwright",
        "--rootdir", str(root),
        "-c", str(root / "pyproject.toml"), *args,
    )  # fmt: skip
