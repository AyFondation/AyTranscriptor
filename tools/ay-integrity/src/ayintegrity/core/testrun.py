"""
version: 2
path: tools/ay-integrity/src/ayintegrity/core/testrun.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-300, AYI-FUN-350, AYI-FUN-220
Description: the test-run file written by the pytest plugin and read by `trace` and `report` —
             per test: node id, level, criteria, static flag, outcome, duration, executed
             lines; per file:
             line and branch totals. Outcome and partial-run rules are pure functions here.
"""

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ayintegrity.core.config import Config

SCHEMA_VERSION = 1
TESTRUN_FILE = ".ayintegrity/test-run.json"
OUTCOMES = ("passed", "failed", "error", "skipped", "xfailed", "xpassed")
_PARAMS = re.compile(r"\[.*\]$")


class TestRunError(Exception):
    """Missing, unreadable or incompatible test-run file.

    Requirements: AYI-FUN-300
    """

    __test__ = False


@dataclass
class TestResult:
    """One collected test (one per parameter set).

    Requirements: AYI-FUN-350
    """

    __test__ = False

    nodeid: str
    levels: list[str]
    criteria: list[str]
    outcome: str
    duration: float
    lines: dict[str, list[int]] = field(default_factory=dict)
    static: bool = False  # marked `static`: inspects files, not judged by T030

    @property
    def base(self) -> str:
        """Node id without parameters: `f.py::test_x[1]` → `f.py::test_x`.

        Requirements: AYI-FUN-220
        """
        return _PARAMS.sub("", self.nodeid)


@dataclass
class FileCoverage:
    """Line and branch totals of one measured file.

    Requirements: AYI-FUN-640
    """

    statements: int
    covered_lines: int
    branches: int
    covered_branches: int
    missing: list[int] = field(default_factory=list)


@dataclass
class TestRun:
    """Content of the test-run file.

    Requirements: AYI-FUN-300, AYI-FUN-350
    """

    __test__ = False

    partial_reasons: list[str] = field(default_factory=list)
    tests: list[TestResult] = field(default_factory=list)
    files: dict[str, FileCoverage] = field(default_factory=dict)
    schema_version: int = SCHEMA_VERSION

    @property
    def partial(self) -> bool:
        """True when the run did not execute the whole test suite.

        Requirements: AYI-FUN-350
        """
        return bool(self.partial_reasons)


def outcome_of(phases: list[tuple[str, str, bool]]) -> str:
    """Outcome of a test from its reports `(when, outcome, xfail)`.

    setup failure → error; teardown failure after a pass → error; call failure → failed;
    skip with xfail → xfailed; pass with xfail → xpassed; any other skip → skipped.

    Requirements: AYI-FUN-350
    """
    by_phase = {when: (outcome, xfail) for when, outcome, xfail in phases}
    setup = by_phase.get("setup", ("passed", False))
    call = by_phase.get("call")
    teardown = by_phase.get("teardown", ("passed", False))
    if setup[0] == "failed":
        return "error"
    if setup[0] == "skipped":
        return "xfailed" if setup[1] else "skipped"
    if call is None:
        return "error" if teardown[0] == "failed" else "skipped"
    if call[0] == "failed":
        return "failed"
    if call[0] == "skipped":
        return "xfailed" if call[1] else "skipped"
    if teardown[0] == "failed":
        return "error"
    return "xpassed" if call[1] else "passed"


def partial_reasons(
    *,
    keyword: str,
    markexpr: str,
    deselected: int,
    explicit_paths: bool,
    last_failed: bool,
    collected: int,
    ran: int,
) -> list[str]:
    """Why a run is partial (empty list: full run).

    Requirements: AYI-FUN-350
    """
    reasons = []
    if keyword:
        reasons.append(f"-k {keyword}")
    if markexpr:
        reasons.append(f"-m {markexpr}")
    if deselected:
        reasons.append(f"{deselected} deselected")
    if explicit_paths:
        reasons.append("explicit test paths")
    if last_failed:
        reasons.append("--lf / --ff")
    if ran < collected:
        reasons.append(f"stopped after {ran} of {collected} tests")
    return reasons


def recorded_run_path(config: Config) -> Path:
    """Location of the test-run file of a project.

    Requirements: AYI-FUN-300
    """
    return config.root / TESTRUN_FILE


def write_testrun(config: Config, run: TestRun) -> Path:
    """Write the test-run file (sorted, for stable diffs).

    Requirements: AYI-FUN-300
    """
    path = recorded_run_path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(run)
    data["tests"] = sorted(data["tests"], key=lambda t: t["nodeid"])
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read_testrun(config: Config) -> TestRun | None:
    """The project's test-run, None when pytest has not written one.

    Requirements: AYI-FUN-300
    """
    path = recorded_run_path(config)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        version = int(data.get("schema_version", 0))
        if version != SCHEMA_VERSION:
            raise TestRunError(
                f"{TESTRUN_FILE}: schema version {version}, expected {SCHEMA_VERSION}: rerun pytest"
            )
        return TestRun(
            partial_reasons=list(data["partial_reasons"]),
            tests=[TestResult(**t) for t in data["tests"]],
            files={name: FileCoverage(**f) for name, f in data["files"].items()},
        )
    except (ValueError, KeyError, TypeError) as exc:
        raise TestRunError(f"{TESTRUN_FILE}: unreadable ({exc}): rerun pytest") from exc
