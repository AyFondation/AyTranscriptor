"""
version: 4
path: tools/ay-integrity/src/ayintegrity/core/rules.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-220
Description: rule catalogue with default severities — must match docs/rules.md (tested).
"""

from ayintegrity.core.findings import Finding, Severity

E = Severity.ERROR
W = Severity.WARNING

RULES: dict[str, tuple[Severity, str]] = {
    "R001": (E, "client function with no matching API operation"),
    "R002": (E, "HTTP call outside the API client module"),
    "R003": (E, "client call differs from the API operation"),
    "R004": (W, "API operation without client function"),
    "R010": (E, "UI type error"),
    "R011": (E, "generated contracts out of date"),
    "R020": (E, "import against the declared layer order"),
    "R030": (E, "HTTP exchange not matching the contract"),
    "T001": (E, "reference to an unknown requirement or criterion"),
    "T002": (W, "reference to a deprecated requirement"),
    "T003": (E, "malformed requirement"),
    "T010": (E, "enforced requirement without implementing code"),
    "T011": (E, "enforced criterion without test"),
    "T012": (E, "failing test for a criterion"),
    "T013": (E, "top-level functional requirement without functional test"),
    "T020": (E, "code without requirement reference"),
    "T021": (W, "code path without any file whose references can be read"),
    "T030": (E, "unproven trace"),
    "T031": (W, "incidental coverage only"),
    "T040": (E, "component coverage below threshold"),
    "T041": (E, "test without level or req marker"),
    "T050": (E, "traceability matrix out of date"),
    "T060": (W, "surviving mutant"),
}


def finding(code: str, path: str, line: int, message: str) -> Finding:
    """Build a finding with the rule's default severity.

    Requirements: AYI-TEC-220
    """
    return Finding(code, RULES[code][0], path, line, message)
