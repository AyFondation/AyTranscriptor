"""
version: 1
path: tools/ay-integrity/tests/unit/test_testrun.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-300, AYI-FUN-350, AYI-FUN-220
Description: test-run model — outcome rules, partial-run rules, file round trip and errors.
"""

from pathlib import Path

import pytest

from ayintegrity.core.config import Config
from ayintegrity.core.testrun import (
    FileCoverage,
    TestResult,
    TestRun,
    TestRunError,
    outcome_of,
    partial_reasons,
    read_testrun,
    recorded_run_path,
    write_testrun,
)

OK = ("passed", False)


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-350.1")
@pytest.mark.parametrize(
    ("phases", "expected"),
    [
        ([("setup", *OK), ("call", *OK), ("teardown", *OK)], "passed"),
        ([("setup", *OK), ("call", "failed", False), ("teardown", *OK)], "failed"),
        ([("setup", "failed", False), ("teardown", *OK)], "error"),
        ([("setup", *OK), ("call", *OK), ("teardown", "failed", False)], "error"),
        ([("setup", "skipped", False), ("teardown", *OK)], "skipped"),
        ([("setup", "skipped", True), ("teardown", *OK)], "xfailed"),
        ([("setup", *OK), ("call", "skipped", False), ("teardown", *OK)], "skipped"),
        ([("setup", *OK), ("call", "skipped", True), ("teardown", *OK)], "xfailed"),
        ([("setup", *OK), ("call", "passed", True), ("teardown", *OK)], "xpassed"),
        ([("setup", *OK), ("teardown", "failed", False)], "error"),
        ([("setup", *OK)], "skipped"),
    ],
)
def test_outcomes_are_distinguished(phases: list[tuple[str, str, bool]], expected: str) -> None:
    assert outcome_of(phases) == expected


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-350.2")
def test_partial_reasons() -> None:
    def reasons(**changes: object) -> list[str]:
        values: dict[str, object] = {
            "keyword": "", "markexpr": "", "deselected": 0, "explicit_paths": False,
            "last_failed": False, "collected": 5, "ran": 5,
        }  # fmt: skip
        values.update(changes)
        return partial_reasons(
            keyword=str(values["keyword"]),
            markexpr=str(values["markexpr"]),
            deselected=int(str(values["deselected"])),
            explicit_paths=bool(values["explicit_paths"]),
            last_failed=bool(values["last_failed"]),
            collected=int(str(values["collected"])),
            ran=int(str(values["ran"])),
        )

    assert reasons() == []
    assert reasons(
        keyword="answer", markexpr="unit", deselected=2, explicit_paths=True,
        last_failed=True, ran=3,
    ) == [
        "-k answer", "-m unit", "2 deselected", "explicit test paths", "--lf / --ff",
        "stopped after 3 of 5 tests",
    ]  # fmt: skip


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-220.1")
def test_parameter_sets_share_a_base_node_id() -> None:
    result = TestResult("tests/t.py::test_x[a-[1]]", ["unit"], [], "passed", 0.0)
    assert result.base == "tests/t.py::test_x"
    assert TestResult("t.py::C::test_y", [], [], "passed", 0.0).base == "t.py::C::test_y"


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-300.1")
def test_round_trip(config: Config) -> None:
    assert read_testrun(config) is None
    run = TestRun(
        ["-k x"],
        [
            TestResult("b.py::t", ["unit"], ["XX-FUN-100.1"], "passed", 0.5, {"src/a.py": [3]}),
            TestResult("a.py::t", ["integration"], [], "failed", 0.1),
        ],
        {"src/a.py": FileCoverage(10, 8, 4, 3, [5, 6])},
    )
    path = write_testrun(config, run)
    assert path == recorded_run_path(config) == config.root / ".ayintegrity/test-run.json"
    loaded = read_testrun(config)
    assert loaded is not None and loaded.partial
    assert [t.nodeid for t in loaded.tests] == ["a.py::t", "b.py::t"]
    assert loaded.files == run.files
    assert loaded.tests[1] == run.tests[0]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-300.1")
@pytest.mark.parametrize(
    ("content", "message"),
    [
        ('{"schema_version": 99}', "schema version 99, expected 1"),
        ("not json", "unreadable"),
        ('{"schema_version": 1, "tests": []}', "unreadable"),
    ],
)
def test_incompatible_or_broken_file(config: Config, content: str, message: str) -> None:
    path: Path = recorded_run_path(config)
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding="utf-8")
    with pytest.raises(TestRunError, match=message):
        read_testrun(config)
