"""
version: 1
path: tools/ay-integrity/tests/unit/test_matrix.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-250, AYI-FUN-230
Description: traceability matrix — states, banner, coverage per type and priority, determinism.
"""

import re
from pathlib import Path

import pytest
from tests.helpers import FUN_FILE, TEC_FILE, inject

from ayintegrity.core.config import load_config
from ayintegrity.core.requirements import load_requirements
from ayintegrity.trace.links import Trace, build_trace
from ayintegrity.trace.matrix import BANNER, coverage_rows, render_matrix

TESTS = "tests/test_demo.py"


def _trace(project: Path) -> Trace:
    config = load_config(project)
    return build_trace(config, load_requirements(config)[0])


def _row(matrix: str, rid: str) -> list[str]:
    line = next(
        ln
        for ln in matrix.splitlines()
        if ln.startswith(f"| {rid} ") or ln.startswith(f"| ↳ {rid} ")
    )
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-250.1")
def test_states_of_requirements_and_criteria(project: Path) -> None:
    inject(project, TESTS, '    @pytest.mark.req("XX-TEC-100.1")\n', "")
    inject(project, "src/demo.py", "Requirements: XX-FUN-110", "Requirements: XX-FUN-100")
    inject(project, "src/ui/app.js", "// requirements: XX-FUN-110", "// requirements: XX-FUN-100")
    inject(project, "src/ui/app.js", "@requirements XX-FUN-110", "@requirements XX-FUN-100")
    matrix = render_matrix(_trace(project))
    assert _row(matrix, "XX-TEC-100")[4] == "⚠"
    assert _row(matrix, "XX-TEC-100.1")[4] == "⚠"
    assert _row(matrix, "XX-FUN-110")[4] == "❌"
    assert _row(matrix, "XX-FUN-110.1")[4] == "❌"
    assert _row(matrix, "XX-FUN-100")[4] == "✅"
    assert _row(matrix, "XX-FUN-120")[4] == "⏸"


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-250.1", "AYI-FUN-230.2")
def test_rows_list_code_tests_and_verification_method(project: Path) -> None:
    inject(project, TEC_FILE, "**Verification**: test", "**Verification**: inspection")
    matrix = render_matrix(_trace(project))
    assert _row(matrix, "XX-FUN-110") == [
        "XX-FUN-110", "Multi-line requirement", "approved", "should", "✅",
        "`src/demo.py::run`<br>`src/ui/app.js`<br>`src/ui/app.js::answer`", "",
    ]  # fmt: skip
    assert _row(matrix, "XX-FUN-110.2")[-1] == "`tests/test_demo.py::test_answer` (unit)"
    assert _row(matrix, "XX-TEC-100")[-1] == "by inspection"


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-250.2")
def test_banner_and_coverage_per_type_and_priority(project: Path) -> None:
    inject(project, TESTS, '    @pytest.mark.req("XX-TEC-100.1")\n', "")
    inject(project, FUN_FILE, "- **Priority**: should", "- **Priority**: could")
    trace = _trace(project)
    assert coverage_rows(trace) == [
        ("FUN", "must", 1, 1),
        ("FUN", "could", 1, 1),
        ("TEC", "must", 1, 0),
    ]
    matrix = render_matrix(trace)
    assert matrix.startswith(BANNER + "\n# Traceability matrix\n")
    assert "do not edit" in BANNER
    assert "| FUN | could | 1 | 1 | 100 % |" in matrix
    assert "| TEC | must | 1 | 0 | 0 % |" in matrix
    assert "| **All** | | 3 | 2 | 67 % |" in matrix


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-250.3")
def test_output_is_deterministic(project: Path) -> None:
    first = render_matrix(_trace(project))
    (project / "src/demo.py").touch()
    assert render_matrix(_trace(project)) == first
    assert "|" not in _row(first, "XX-FUN-110.1")[1]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-250.2")
def test_pipes_in_texts_are_escaped(project: Path) -> None:
    inject(project, TEC_FILE, "Layers are respected.", "Layers a | b are respected.")
    assert "| ↳ XX-TEC-100.1 | Layers a \\| b are respected. |" in render_matrix(_trace(project))
