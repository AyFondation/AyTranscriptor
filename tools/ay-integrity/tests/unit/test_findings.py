"""
version: 1
path: tools/ay-integrity/tests/unit/test_findings.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-150, AYI-FUN-840
Description: finding model — ordering, de-duplication, severity overrides, output formats.
"""

import json

import pytest

from ayintegrity.core.findings import (
    Finding,
    Severity,
    apply_severities,
    has_errors,
    normalise,
    to_json,
)

A = Finding("T003", Severity.ERROR, "b.md", 3, "x")
B = Finding("T001", Severity.ERROR, "a.md", 9, "y")
C = Finding("T002", Severity.WARNING, "b.md", 3, "w")
D = Finding("T001", Severity.ERROR, "b.md", 1, "z")


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-150.1")
def test_normalise_sorts_by_path_line_code_and_removes_duplicates() -> None:
    assert normalise([A, C, B, A, D]) == [B, D, C, A]


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-150.1")
def test_apply_severities_overrides_drops_off_and_keeps_order() -> None:
    result = apply_severities([A, C, B], {"T002": "error", "T001": "off"})
    assert [(f.code, f.severity) for f in result] == [
        ("T002", Severity.ERROR),
        ("T003", Severity.ERROR),
    ]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-840.1")
def test_has_errors_ignores_warnings() -> None:
    assert has_errors([C, A])
    assert not has_errors([C])
    assert not has_errors([])


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-840.2")
def test_text_and_json_carry_the_same_finding() -> None:
    assert A.format() == "T003 error b.md:3 x"
    assert json.loads(to_json([A])) == [
        {"code": "T003", "severity": "error", "path": "b.md", "line": 3, "message": "x"}
    ]
