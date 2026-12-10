"""
version: 1
path: tools/ay-integrity/src/ayintegrity/core/findings.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-150, AYI-FUN-840
Description: shared finding model — every check reports through it, every command prints,
             filters and serialises findings the same way.
"""

import json
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, replace
from enum import StrEnum


class Severity(StrEnum):
    """Severity of a finding.

    Requirements: AYI-TEC-150
    """

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass(frozen=True)
class Finding:
    """One rule violation (or information) at a location.

    Requirements: AYI-TEC-150
    """

    code: str
    severity: Severity
    path: str
    line: int
    message: str

    def format(self) -> str:
        """Render as `<code> <severity> <path>:<line> <message>`.

        Requirements: AYI-FUN-840
        """
        return f"{self.code} {self.severity} {self.path}:{self.line} {self.message}"


def normalise(findings: Iterable[Finding]) -> list[Finding]:
    """Remove duplicates and sort by path, line, code, message.

    Requirements: AYI-TEC-150
    """
    unique = set(findings)
    return sorted(unique, key=lambda f: (f.path, f.line, f.code, f.message))


def apply_severities(findings: Iterable[Finding], overrides: Mapping[str, str]) -> list[Finding]:
    """Apply configured severities (`error` / `warning` / `off`) per rule code.

    Requirements: AYI-TEC-150
    """
    result: list[Finding] = []
    for finding in findings:
        level = overrides.get(finding.code)
        if level == "off":
            continue
        if level is not None:
            finding = replace(finding, severity=Severity(level))
        result.append(finding)
    return normalise(result)


def has_errors(findings: Iterable[Finding]) -> bool:
    """True when at least one finding is an error (gate failure).

    Requirements: AYI-FUN-840
    """
    return any(f.severity is Severity.ERROR for f in findings)


def to_json(findings: Iterable[Finding]) -> str:
    """Serialise findings as a JSON array (same content as the text output).

    Requirements: AYI-FUN-840
    """
    return json.dumps([asdict(f) for f in findings], indent=2, ensure_ascii=False)
