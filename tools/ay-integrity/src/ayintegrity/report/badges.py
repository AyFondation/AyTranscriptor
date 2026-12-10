"""
version: 1
path: tools/ay-integrity/src/ayintegrity/report/badges.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-660
Description: badge data of a report — one JSON file per figure in the shields.io «endpoint»
             format (schemaVersion 1, label, message, color): coverage of each component,
             share of approved `must` requirements verified, gate status. Only these figures
             leave the repository when a CI publishes them.
"""

import json
from pathlib import Path

from ayintegrity.core.findings import Finding, Severity
from ayintegrity.report.relevance import Relevance
from ayintegrity.trace.links import Trace
from ayintegrity.trace.matrix import coverage_rows

GREEN, YELLOW, RED = "green", "yellow", "red"
REQUIREMENTS_YELLOW = 80  # % of verified `must` requirements from which the badge is yellow

Badge = dict[str, str | int]


def _badge(label: str, message: str, color: str) -> Badge:
    return {"schemaVersion": 1, "label": label, "message": message, "color": color}


def requirements_badge(approved: int, verified: int) -> Badge:
    """Share of approved `must` requirements verified, rounded as in the matrix.

    Requirements: AYI-FUN-660
    """
    share = round(100 * verified / approved) if approved else 100
    color = GREEN if verified == approved else YELLOW if share >= REQUIREMENTS_YELLOW else RED
    return _badge("requirements", f"{share} % verified", color)


def badges(rel: Relevance, trace: Trace, findings: list[Finding]) -> dict[str, Badge]:
    """The badges of a report, by file name.

    Requirements: AYI-FUN-660
    """
    result: dict[str, Badge] = {}
    for component in rel.components:
        color = GREEN if component.percent >= component.minimum else RED
        result[f"coverage-{component.name}.json"] = _badge(
            f"coverage {component.name}", f"{component.percent:.1f} %", color
        )
    must = [(approved, done) for _t, prio, approved, done in coverage_rows(trace) if prio == "must"]
    result["requirements.json"] = requirements_badge(
        sum(a for a, _ in must), sum(d for _, d in must)
    )
    errors = sum(1 for f in findings if f.severity is Severity.ERROR)
    result["gates.json"] = (
        _badge("ay-integrity", f"{errors} errors", RED)
        if errors
        else _badge("ay-integrity", "passing", GREEN)
    )
    return result


def write_badges(directory: Path, data: dict[str, Badge]) -> None:
    """Write each badge as `<directory>/<name>`.

    Requirements: AYI-FUN-660
    """
    directory.mkdir(parents=True, exist_ok=True)
    for name, badge in data.items():
        (directory / name).write_text(json.dumps(badge) + "\n", encoding="utf-8")
