"""
version: 1
path: tools/ay-integrity/tests/unit/test_requirements.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-100, AYI-FUN-110, AYI-FUN-120, AYI-FUN-130, AYI-FUN-140
Description: requirement parsing, format validation (one injected defect per rule),
             reference resolution, hierarchy and statistics — on the `basic` fixture.
"""

from pathlib import Path

import pytest
from tests.helpers import FUN_FILE, TEC_FILE, inject

from ayintegrity.core.config import Config
from ayintegrity.core.findings import Finding, Severity
from ayintegrity.core.requirements import load_requirements, requirement_files

CHILD_BLOCK = """
### XX-FUN-130 — Grandchild
- **Status**: approved
- **Priority**: must
- **Parent**: XX-FUN-110
- **Statement**: The system SHALL do more.
- **Acceptance criteria**:
  1. `XX-FUN-130.1` More.
- **Verification**: test
- **Source**: fixture
"""
PARENT_LINE = "- **Parent**: XX-FUN-100\n- **Statement**: When"


def _append(project: Path, rel: str, text: str) -> None:
    path = project / rel
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


def _messages(config: Config, code: str = "T003") -> list[str]:
    _reqset, findings = load_requirements(config)
    return [f"{f.path}:{f.line} {f.message}" for f in findings if f.code == code]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-100.1")
def test_clean_fixture_has_no_finding(config: Config) -> None:
    reqset, findings = load_requirements(config)
    assert findings == []
    assert sorted(reqset.requirements) == ["XX-FUN-100", "XX-FUN-110", "XX-FUN-120", "XX-TEC-100"]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-100.1")
def test_readme_and_matrix_are_not_requirement_files(project: Path, config: Config) -> None:
    (project / "requirements" / "TRACEABILITY.md").write_text(
        "### XX-FUN-1 — x\n", encoding="utf-8"
    )
    assert [p.name for p in requirement_files(config)] == ["FUN-100-demo.md", "TEC-100-demo.md"]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-110.1")
def test_fields_are_extracted_with_multi_line_values(config: Config) -> None:
    req = load_requirements(config)[0].requirements["XX-FUN-110"]
    assert req.title == "Multi-line requirement"
    assert set(req.fields) == {
        "Status", "Priority", "Parent", "Statement", "Rationale",
        "Acceptance criteria", "Verification", "Source", "Notes",
    }  # fmt: skip
    assert req.get("Statement") == "When the user asks, the system SHALL answer on two lines."
    assert (req.status, req.priority, req.parent, req.verification) == (
        "approved", "should", "XX-FUN-100", "test",
    )  # fmt: skip
    assert req.get("Notes") == "see `XX-TEC-100`."
    assert req.get("Missing") == ""


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-110.2")
def test_criteria_have_id_text_and_requirement(config: Config) -> None:
    reqset = load_requirements(config)[0]
    criteria = reqset.requirements["XX-FUN-110"].criteria
    assert [(c.id, c.number, c.text) for c in criteria] == [
        ("XX-FUN-110.1", 1, "First criterion continued on a second line."),
        ("XX-FUN-110.2", 2, "Second criterion."),
    ]
    assert {c.requirement_id for c in criteria} == {"XX-FUN-110"}
    assert sorted(reqset.criteria) == [
        "XX-FUN-100.1", "XX-FUN-110.1", "XX-FUN-110.2", "XX-TEC-100.1",
    ]  # fmt: skip


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-110.3")
def test_elements_keep_path_and_line(config: Config) -> None:
    req = load_requirements(config)[0].requirements["XX-FUN-110"]
    assert (req.path, req.line) == (FUN_FILE, 13)
    assert req.fields["Statement"].line == 17
    assert [(c.path, c.line) for c in req.criteria] == [(FUN_FILE, 21), (FUN_FILE, 23)]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-110.1")
def test_fenced_examples_are_ignored(project: Path, config: Config) -> None:
    _append(project, FUN_FILE, "\n```markdown\n### XX-FUN-130 — Example only\n```\n")
    reqset, findings = load_requirements(config)
    assert "XX-FUN-130" not in reqset.requirements
    assert findings == []


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-120.1")
@pytest.mark.parametrize(
    ("rel", "old", "new", "expected"),
    [
        (FUN_FILE, "### XX-FUN-120 — Old", "### XX-FUN-100 — Old", "duplicate id XX-FUN-100"),
        (
            FUN_FILE,
            "### XX-FUN-120 — Old",
            "### XX-FUN-12 — Old",
            "id does not match XX-<TYPE>-<NNN>",
        ),
        (FUN_FILE, "### XX-FUN-120 — Old", "### XX-DOC-120 — Old", "type DOC not configured"),
        (FUN_FILE, "### XX-FUN-120 — Old", "### XX-FUN-220 — Old", "area does not match file"),
        (TEC_FILE, "- **Source**: fixture\n", "", "missing field 'Source'"),
        (TEC_FILE, "**Status**: approved", "**Status**: done", "Status 'done' not in"),
        (TEC_FILE, "**Priority**: must", "**Priority**: high", "Priority 'high' not in"),
        (
            TEC_FILE,
            "**Verification**: test",
            "**Verification**: demo",
            "Verification 'demo' not in",
        ),
        (TEC_FILE, "SHALL be built", "is built", "statement without SHALL / SHOULD / MAY"),
    ],
)
def test_format_defects_are_reported(
    project: Path, config: Config, rel: str, old: str, new: str, expected: str
) -> None:
    inject(project, rel, old, new)
    messages = _messages(config)
    assert any(expected in m for m in messages), messages


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-120.1")
@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        (
            "- **Source**: fixture\n",
            "- **Owner**: me\n- **Source**: fixture\n",
            "unknown field 'Owner'",
        ),
        (
            "- **Source**: fixture\n",
            "- **Source**: fixture\n- **Source**: again\n",
            "duplicate field 'Source'",
        ),
        ("- **Source**: fixture\n", "- **Source**: fixture\nstray text\n", "unexpected line"),
        (
            "### XX-TEC-100 — Demo architecture",
            "### XX-TEC-100 Demo architecture",
            "malformed requirement heading",
        ),
    ],
)
def test_block_structure_defects_are_reported(
    project: Path, config: Config, old: str, new: str, expected: str
) -> None:
    inject(project, TEC_FILE, old, new)
    messages = _messages(config)
    assert any(m.startswith(TEC_FILE) and expected in m for m in messages), messages


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-120.1")
def test_badly_named_area_file_is_reported(project: Path, config: Config) -> None:
    (project / TEC_FILE).rename(project / "requirements/technical/architecture.md")
    assert _messages(config) == [
        "requirements/technical/architecture.md:1 file name not <TYPE>-<area>00-<topic>.md"
    ]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-120.2")
@pytest.mark.parametrize(
    ("new", "expected"),
    [
        ("- **Statement**: When", "XX-FUN-110: missing field 'Parent'"),
        (
            "- **Parent**: XX-FUN-900\n- **Statement**: When",
            "XX-FUN-110: unknown parent XX-FUN-900",
        ),
        (
            "- **Parent**: XX-TEC-100\n- **Statement**: When",
            "XX-FUN-110: parent XX-TEC-100 is of another type",
        ),
    ],
)
def test_parent_defects_are_reported(
    project: Path, config: Config, new: str, expected: str
) -> None:
    inject(project, FUN_FILE, PARENT_LINE, new)
    messages = _messages(config)
    assert any(expected in m for m in messages), messages


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-120.3")
@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        (
            "- **Acceptance criteria**:\n  1. `XX-TEC-100.1` Layers are respected.\n",
            "",
            "XX-TEC-100: verification 'test' without acceptance criteria",
        ),
        (
            "`XX-TEC-100.1`",
            "`XX-TEC-101.1`",
            "criterion XX-TEC-101.1 numbered 1: expected XX-TEC-100.1",
        ),
        (
            "1. `XX-TEC-100.1`",
            "2. `XX-TEC-100.2`",
            "criterion XX-TEC-100.2 numbered 2: expected XX-TEC-100.1",
        ),
    ],
)
def test_criteria_defects_are_reported(
    project: Path, config: Config, old: str, new: str, expected: str
) -> None:
    inject(project, TEC_FILE, old, new)
    messages = _messages(config)
    assert any(expected in m for m in messages), messages


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-120.3")
def test_non_test_verification_may_have_no_criteria(config: Config) -> None:
    assert load_requirements(config)[0].requirements["XX-FUN-120"].criteria == []
    assert _messages(config) == []


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-130.1")
@pytest.mark.parametrize("ref", ["XX-FUN-990", "XX-FUN-110.7"])
def test_unknown_reference_is_t001_with_location(project: Path, config: Config, ref: str) -> None:
    inject(project, TEC_FILE, "`XX-FUN-110.1`", f"`{ref}`")
    _reqset, findings = load_requirements(config)
    assert findings == [Finding("T001", Severity.ERROR, TEC_FILE, 7, f"unknown reference {ref}")]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-130.2")
def test_reference_to_deprecated_requirement_is_t002(project: Path, config: Config) -> None:
    inject(project, TEC_FILE, "`XX-FUN-110.1`", "`XX-FUN-120`")
    assert _messages(config, "T002") == [f"{TEC_FILE}:7 reference to deprecated XX-FUN-120"]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-130.2")
def test_deprecated_requirement_may_reference_deprecated(project: Path, config: Config) -> None:
    inject(project, FUN_FILE, "MAY do the old thing.", "MAY do the old thing, see `XX-FUN-120`.")
    assert _messages(config, "T002") == []


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-140.2")
def test_descendants_follow_the_parent_chain(project: Path, config: Config) -> None:
    _append(project, FUN_FILE, CHILD_BLOCK)
    reqset, findings = load_requirements(config)
    assert findings == []
    assert reqset.children("XX-FUN-100") == ["XX-FUN-110", "XX-FUN-120"]
    assert reqset.descendants("XX-FUN-100") == [
        "XX-FUN-100", "XX-FUN-110", "XX-FUN-120", "XX-FUN-130",
    ]  # fmt: skip
    assert reqset.descendants("XX-FUN-110") == ["XX-FUN-110", "XX-FUN-130"]
    assert reqset.descendants("XX-FUN-999") == []


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-140.1")
def test_stats_count_by_type_area_status_priority(config: Config) -> None:
    assert load_requirements(config)[0].stats() == {
        "total": {"requirements": 4, "criteria": 4},
        "type": {"FUN": 3, "TEC": 1},
        "area": {"FUN-100": 3, "TEC-100": 1},
        "status": {"approved": 3, "deprecated": 1},
        "priority": {"could": 1, "must": 2, "should": 1},
    }
