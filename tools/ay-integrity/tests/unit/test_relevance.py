"""
version: 2
path: tools/ay-integrity/tests/unit/test_relevance.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-600, AYI-FUN-620, AYI-FUN-630, AYI-FUN-640, AYI-FUN-650
Description: relevance analysis on hand-made test runs over the `basic` fixture — function
             statuses, import-time lines, non-measurable requirements, static tests,
             components, rendering.
"""

from pathlib import Path

import pytest
from tests.helpers import inject

from ayintegrity.core.config import load_config
from ayintegrity.core.requirements import load_requirements
from ayintegrity.core.testrun import FileCoverage, TestResult, TestRun
from ayintegrity.report.relevance import (
    INCIDENTAL,
    OWN,
    UNCOVERED,
    UNMEASURED,
    ComponentCoverage,
    Relevance,
    analyse,
)
from ayintegrity.report.render import render_markdown, render_text
from ayintegrity.trace.links import build_trace

DEMO = "src/demo.py"
FULL = {DEMO: FileCoverage(7, 7, 0, 0, [])}


def _test(
    nodeid: str, criteria: list[str], lines: list[int], level: str = "unit", static: bool = False
) -> TestResult:
    lines_by_file = {DEMO: lines} if lines else {}
    return TestResult(nodeid, [level], criteria, "passed", 0.0, lines_by_file, static)


def _analyse(project: Path, tests: list[TestResult], files: dict[str, FileCoverage]) -> Relevance:
    config = load_config(project)
    run = TestRun([], tests, files)
    return analyse(build_trace(config, load_requirements(config)[0], run), run)


def _codes(rel: Relevance) -> list[str]:
    return [f"{f.code} {f.message}" for f in rel.findings]


E2E = "tests/test_end_to_end.py::test_demo_end_to_end"
ANSWER = "tests/test_demo.py::test_answer"
LAYERS = "tests/test_demo.py::TestLayers::test_layers"


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-630.1")
def test_function_statuses(project: Path) -> None:
    rel = _analyse(
        project,
        [
            _test(E2E, ["XX-FUN-100.1"], [15, 19], "functional"),
            _test(ANSWER, ["XX-FUN-110.1", "XX-FUN-110.2"], []),
            _test(LAYERS, ["XX-TEC-100.1"], []),
        ],
        FULL,
    )
    statuses = {label: (u.refs, u.status) for label, u in rel.units.items()}
    assert statuses == {
        "src/demo.py::run": (["XX-FUN-110"], INCIDENTAL),
        "src/demo.py::_helper": (["XX-FUN-100"], OWN),
        "src/demo.py::Layers.check": (["XX-TEC-100"], UNCOVERED),
        "src/ui/app.js::answer": (["XX-FUN-110"], UNMEASURED),
        "src/ui/app.js::helper": (["XX-FUN-110"], UNMEASURED),
    }
    assert _codes(rel) == [
        f"T030 {ANSWER} claims XX-FUN-110 but executes no code of it or a descendant",
        f"T030 {LAYERS} claims XX-TEC-100 but executes no code of it or a descendant",
        f"T031 src/demo.py::run (XX-FUN-110) is executed only by tests of other "
        f"requirements: {E2E}",
    ]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-620.1")
def test_import_time_lines_prove_nothing(project: Path) -> None:
    rel = _analyse(project, [_test(LAYERS, ["XX-TEC-100.1"], [10, 18, 22, 27])], FULL)
    assert [f.code for f in rel.findings if f.code == "T030"] == ["T030"]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-620.2")
def test_a_static_test_is_not_judged_but_verifies_and_is_listed(project: Path) -> None:
    judged = _analyse(project, [_test(LAYERS, ["XX-TEC-100.1"], [])], FULL)
    assert [f.code for f in judged.findings if f.code == "T030"] == ["T030"]
    rel = _analyse(project, [_test(LAYERS, ["XX-TEC-100.1"], [], static=True)], FULL)
    assert not [f for f in rel.findings if f.code == "T030"]
    assert rel.trace.state("XX-TEC-100") == judged.trace.state("XX-TEC-100")  # still verifies
    text = render_text(rel, ["XX-TEC-100"])
    assert f"Static tests (not judged by T030)\n  {LAYERS} — XX-TEC-100.1" in text
    assert f"  {LAYERS} — unit, static, passed" in text
    markdown = render_markdown(rel, [])
    assert f"## Static tests (not judged by T030)\n\n- {LAYERS} — XX-TEC-100.1" in markdown
    assert "Static tests" not in render_text(judged, [])


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-620.1")
def test_requirement_without_measurable_code_is_not_judged(project: Path) -> None:
    inject(project, DEMO, "Requirements: XX-FUN-110", "Requirements: XX-FUN-100")
    rel = _analyse(project, [_test(ANSWER, ["XX-FUN-110.1", "XX-FUN-110.2"], [])], FULL)
    assert not [f for f in rel.findings if f.code == "T030"]  # FUN-110 lives in JS only


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-630.1")
def test_not_enforced_requirements_are_not_judged(project: Path) -> None:
    inject(
        project,
        "requirements/technical/TEC-100-demo.md",
        "**Status**: approved",
        "**Status**: draft",
    )
    rel = _analyse(project, [_test(ANSWER, ["XX-FUN-110.1"], [15, 19, 29])], FULL)
    assert [f.code for f in rel.findings if f.code in ("T030", "T031")] == []


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-640.1", "AYI-FUN-640.2")
def test_components_formula_and_uncovered_requirements(project: Path) -> None:
    inject(
        project,
        "pyproject.toml",
        "[tool.ayintegrity.trace]\n",
        '[tool.ayintegrity.components.server]\npaths = ["src"]\ncoverage_min = 90\n\n'
        '[tool.ayintegrity.components.ui]\npaths = ["src/ui"]\n\n[tool.ayintegrity.trace]\n',
    )
    files = {DEMO: FileCoverage(statements=7, covered_lines=4, branches=3, covered_branches=2,
                                missing=[15, 19, 29])}  # fmt: skip
    rel = _analyse(project, [_test(E2E, ["XX-FUN-100.1"], [], "functional")], files)
    assert rel.components == [
        ComponentCoverage(
            "server", 90, 6, 10, [("XX-FUN-100", 1), ("XX-FUN-110", 1), ("XX-TEC-100", 1)]
        )
    ]
    assert rel.components[0].percent == 60.0
    assert ComponentCoverage("x", 85, 0, 0).percent == 100.0
    t040 = [f.message for f in rel.findings if f.code == "T040"]
    assert t040 == [
        "component server: 60.0 % < 90 % (lines + branches); most uncovered: "
        "XX-FUN-100 (1 lines), XX-FUN-110 (1 lines), XX-TEC-100 (1 lines)"
    ]
    text = render_text(rel, ["XX-FUN-120"])
    assert "  server: 60.0 % (minimum 90 %), lines + branches 6/10" in text
    assert "  ui: no Python coverage data (JavaScript coverage: phase 2)" in text
    assert "XX-FUN-120 — Old behaviour ⏸\n  code\n    no function references it directly" in text


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-640.2")
def test_uncovered_lines_outside_referenced_functions(project: Path) -> None:
    inject(
        project,
        "pyproject.toml",
        "[tool.ayintegrity.trace]\n",
        '[tool.ayintegrity.components.server]\npaths = ["src"]\n\n[tool.ayintegrity.trace]\n',
    )
    inject(project, DEMO, '    """Run the demo.\n\n    Requirements: XX-FUN-110\n    """\n', "")
    files = {DEMO: FileCoverage(8, 2, 0, 0, [1, 11])}
    rel = _analyse(project, [], files)
    assert rel.components[0].uncovered_by_requirement == [
        ("(no function)", 1),
        ("(no reference)", 1),
    ]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-650.1")
def test_markdown_lists_findings_and_sections(project: Path) -> None:
    rel = _analyse(project, [_test(LAYERS, ["XX-TEC-100.1"], [29])], FULL)
    rel.run.partial_reasons.append("-k demo")
    markdown = render_markdown(rel, ["XX-FUN-110"])
    assert "- **partial test run: -k demo (gates not authoritative)**" in markdown
    assert "## Findings\n\nNone." not in markdown
    assert "- `T013` error" in markdown
    assert "## XX-FUN-110 — Multi-line requirement ⚠" in markdown
    assert (
        "- XX-FUN-110.2 Second criterion.\n  - tests/test_demo.py::test_answer — unit, not run"
        in (markdown)
    )
    clean = render_markdown(_analyse(project, [], {}), [])
    assert "## Findings\n\n- `T013`" in clean


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-630.1")
def test_inherited_references_count_as_a_group(project: Path) -> None:
    inject(project, DEMO, "requirements: XX-FUN-100\n", "requirements: XX-FUN-110, XX-TEC-100\n")
    alone = _analyse(project, [_test(E2E, ["XX-FUN-100.1"], [19], "functional")], FULL)
    assert [f.message for f in alone.findings if f.code == "T031"] == [
        "src/demo.py::_helper (XX-FUN-110, XX-TEC-100) is executed only by tests of other "
        f"requirements: {E2E}"
    ]
    # A test of XX-TEC-100 only: the helper serves one of its file's requirements — no T031,
    # although no test of XX-FUN-110 runs it.
    owned = _analyse(project, [_test(LAYERS, ["XX-TEC-100.1"], [19, 29])], FULL)
    assert [f for f in owned.findings if f.code == "T031"] == []
    assert owned.units["src/demo.py::_helper"].status == OWN
