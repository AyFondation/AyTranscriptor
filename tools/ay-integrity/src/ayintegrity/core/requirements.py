"""
version: 1
path: tools/ay-integrity/src/ayintegrity/core/requirements.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-100, AYI-FUN-110, AYI-FUN-120, AYI-FUN-130, AYI-FUN-140
Description: requirement files → structured model (blocks, fields, criteria, locations),
             format validation (T003), cross-reference resolution in requirement texts
             (T001, T002), hierarchy and statistics. Format: docs/requirements-format.md.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from ayintegrity.core.config import Config
from ayintegrity.core.findings import Finding
from ayintegrity.core.rules import finding

STATUSES = ("draft", "approved", "deprecated")
PRIORITIES = ("must", "should", "could")
VERIFICATIONS = ("test", "inspection", "analysis")
REQUIRED_FIELDS = ("Status", "Priority", "Statement", "Verification", "Source")
KNOWN_FIELDS = (
    "Status", "Priority", "Parent", "Statement", "Rationale",
    "Acceptance criteria", "Verification", "Source", "Notes",
)  # fmt: skip
CRITERIA_FIELD = "Acceptance criteria"

_HEADING = re.compile(r"^### (?P<id>\S+) — (?P<title>\S.*)$")
_SECTION = re.compile(r"^#{1,3} ")
_FIELD = re.compile(r"^- \*\*(?P<name>[A-Za-z ]+)\*\*:\s?(?P<value>.*)$")
_CRITERION = re.compile(r"^\s{2,}(?P<n>\d+)\.\s+`(?P<id>[^`]+)`\s*(?P<text>.*)$")
_CONTINUATION = re.compile(r"^\s{2,}\S")
_AREA_FILE = re.compile(r"^(?P<type>[A-Z]+)-(?P<area>\d)00-[\w-]+\.md$")
_KEYWORD = re.compile(r"\b(SHALL|SHOULD|MAY)\b")


@dataclass
class FieldValue:
    """Value of a requirement field with its location.

    Requirements: AYI-FUN-110
    """

    value: str
    line: int


@dataclass
class Criterion:
    """Acceptance criterion `<requirement id>.<n>`.

    Requirements: AYI-FUN-110
    """

    id: str
    number: int
    text: str
    path: str
    line: int
    requirement_id: str


@dataclass
class Requirement:
    """One requirement block.

    Requirements: AYI-FUN-110
    """

    id: str
    title: str
    path: str
    line: int
    fields: dict[str, FieldValue] = field(default_factory=dict)
    criteria: list[Criterion] = field(default_factory=list)

    def get(self, name: str) -> str:
        """Field value, empty string when absent.

        Requirements: AYI-FUN-110
        """
        item = self.fields.get(name)
        return item.value if item else ""

    @property
    def status(self) -> str:
        """Requirements: AYI-FUN-110"""
        return self.get("Status")

    @property
    def priority(self) -> str:
        """Requirements: AYI-FUN-110"""
        return self.get("Priority")

    @property
    def parent(self) -> str:
        """Requirements: AYI-FUN-110"""
        return self.get("Parent")

    @property
    def verification(self) -> str:
        """Requirements: AYI-FUN-110"""
        return self.get("Verification")


@dataclass
class RequirementSet:
    """All requirements of a project, indexed by id.

    Requirements: AYI-FUN-110, AYI-FUN-140
    """

    requirements: dict[str, Requirement] = field(default_factory=dict)

    @property
    def criteria(self) -> dict[str, Criterion]:
        """All criteria indexed by id.

        Requirements: AYI-FUN-110
        """
        return {c.id: c for r in self.requirements.values() for c in r.criteria}

    def children(self, req_id: str) -> list[str]:
        """Direct children ids, sorted.

        Requirements: AYI-FUN-140
        """
        return sorted(r.id for r in self.requirements.values() if r.parent == req_id)

    def descendants(self, req_id: str) -> list[str]:
        """`req_id` and every requirement whose parent chain contains it, sorted.

        Requirements: AYI-FUN-140
        """
        result: set[str] = set()
        pending = [req_id] if req_id in self.requirements else []
        while pending:
            current = pending.pop()
            if current in result:
                continue
            result.add(current)
            pending.extend(self.children(current))
        return sorted(result)

    def stats(self) -> dict[str, dict[str, int]]:
        """Counts per type, area, status and priority, plus totals.

        Requirements: AYI-FUN-140
        """
        reqs = list(self.requirements.values())
        by_type = Counter(r.id.split("-")[1] for r in reqs if r.id.count("-") == 2)
        by_area = Counter(
            f"{r.id.split('-')[1]}-{r.id.split('-')[2][0]}00" for r in reqs if r.id.count("-") == 2
        )
        return {
            "total": {"requirements": len(reqs), "criteria": sum(len(r.criteria) for r in reqs)},
            "type": dict(sorted(by_type.items())),
            "area": dict(sorted(by_area.items())),
            "status": dict(sorted(Counter(r.status for r in reqs).items())),
            "priority": dict(sorted(Counter(r.priority for r in reqs).items())),
        }


def requirement_files(config: Config) -> list[Path]:
    """Requirement files: every `*.md` under the requirements dir except READMEs and the matrix.

    Requirements: AYI-FUN-100
    """
    base = config.requirements_dir
    matrix = (config.root / str(config.trace["matrix"])).resolve()
    return sorted(
        p for p in base.rglob("*.md") if p.name.lower() != "readme.md" and p.resolve() != matrix
    )


def parse_file(path: Path, rel: str) -> tuple[list[Requirement], list[Finding]]:
    """Parse one area file into requirement blocks.

    Requirements: AYI-FUN-110, AYI-FUN-120
    """
    requirements: list[Requirement] = []
    findings: list[Finding] = []
    current: Requirement | None = None
    last_field: FieldValue | None = None
    last_criterion: Criterion | None = None
    in_criteria = False
    in_fence = False

    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        heading = _HEADING.match(line)
        if heading:
            current = Requirement(heading["id"], heading["title"].strip(), rel, number)
            requirements.append(current)
            last_field, last_criterion, in_criteria = None, None, False
            continue
        if _SECTION.match(line):
            if line.startswith("### "):
                findings.append(finding("T003", rel, number, "malformed requirement heading"))
            current, last_field, last_criterion, in_criteria = None, None, None, False
            continue
        if current is None or not line.strip() or line.lstrip().startswith("<!--"):
            continue
        field_match = _FIELD.match(line)
        if field_match:
            name = field_match["name"].strip()
            if name not in KNOWN_FIELDS:
                findings.append(
                    finding("T003", rel, number, f"{current.id}: unknown field {name!r}")
                )
            if name in current.fields:
                findings.append(
                    finding("T003", rel, number, f"{current.id}: duplicate field {name!r}")
                )
            last_field = FieldValue(field_match["value"].strip(), number)
            current.fields[name] = last_field
            in_criteria = name == CRITERIA_FIELD
            last_criterion = None
            continue
        criterion_match = _CRITERION.match(line) if in_criteria else None
        if criterion_match:
            last_criterion = Criterion(
                id=criterion_match["id"],
                number=int(criterion_match["n"]),
                text=criterion_match["text"].strip(),
                path=rel,
                line=number,
                requirement_id=current.id,
            )
            current.criteria.append(last_criterion)
            continue
        if _CONTINUATION.match(line):
            if last_criterion is not None:
                last_criterion.text = f"{last_criterion.text} {line.strip()}".strip()
                continue
            if last_field is not None:
                last_field.value = f"{last_field.value} {line.strip()}".strip()
                continue
        findings.append(finding("T003", rel, number, f"{current.id}: unexpected line"))
    return requirements, findings


def load_requirements(config: Config) -> tuple[RequirementSet, list[Finding]]:
    """Parse every requirement file and validate the whole set.

    Requirements: AYI-FUN-100
    """
    reqset = RequirementSet()
    findings: list[Finding] = []
    for path in requirement_files(config):
        rel = path.relative_to(config.root).as_posix()
        parsed, file_findings = parse_file(path, rel)
        findings.extend(file_findings)
        findings.extend(_check_file_name(path, rel, parsed, config))
        for req in parsed:
            if req.id in reqset.requirements:
                first = reqset.requirements[req.id]
                findings.append(
                    finding(
                        "T003",
                        rel,
                        req.line,
                        f"duplicate id {req.id} (first at {first.path}:{first.line})",
                    )
                )
                continue
            reqset.requirements[req.id] = req
    findings.extend(validate(reqset, config))
    findings.extend(check_text_references(reqset, config))
    return reqset, findings


def id_pattern(config: Config) -> re.Pattern[str]:
    """Regex of a valid requirement id for this project.

    Requirements: AYI-FUN-120
    """
    return re.compile(rf"^{re.escape(config.prefix)}-(?P<type>[A-Z]+)-(?P<num>\d{{3}})$")


def reference_pattern(config: Config) -> re.Pattern[str]:
    """Regex finding requirement or criterion ids in free text.

    Requirements: AYI-FUN-130
    """
    return re.compile(rf"\b{re.escape(config.prefix)}-[A-Z]+-\d{{3}}(?:\.\d+)?\b")


def validate(reqset: RequirementSet, config: Config) -> list[Finding]:
    """Format rules of each requirement (T003).

    Requirements: AYI-FUN-120
    """
    findings: list[Finding] = []
    pattern = id_pattern(config)
    types = set(config.trace["types"])
    for req in reqset.requirements.values():

        def report(message: str, line: int | None = None, req: Requirement = req) -> None:
            findings.append(finding("T003", req.path, line or req.line, f"{req.id}: {message}"))

        match = pattern.match(req.id)
        if not match:
            report(f"id does not match {config.prefix}-<TYPE>-<NNN>")
            continue
        if match["type"] not in types:
            report(f"type {match['type']} not configured ({', '.join(sorted(types))})")
        for name in REQUIRED_FIELDS:
            if not req.get(name):
                report(f"missing field {name!r}")
        for name, allowed in (
            ("Status", STATUSES),
            ("Priority", PRIORITIES),
            ("Verification", VERIFICATIONS),
        ):
            value = req.get(name)
            if value and value not in allowed:
                report(f"{name} {value!r} not in {', '.join(allowed)}", req.fields[name].line)
        statement = req.fields.get("Statement")
        if statement and not _KEYWORD.search(statement.value):
            report("statement without SHALL / SHOULD / MAY", statement.line)
        _validate_parent(req, match["type"], match["num"], reqset, report)
        _validate_criteria(req, report)
    return findings


def _validate_parent(
    req: Requirement, typ: str, num: str, reqset: RequirementSet, report: "_Report"
) -> None:
    parent = req.fields.get("Parent")
    if parent is None:
        if not num.endswith("00"):
            report("missing field 'Parent'")
        return
    target = reqset.requirements.get(parent.value)
    if target is None:
        report(f"unknown parent {parent.value}", parent.line)
    elif target.id.split("-")[1] != typ:
        report(f"parent {parent.value} is of another type", parent.line)


def _validate_criteria(req: Requirement, report: "_Report") -> None:
    if req.verification == "test" and not req.criteria:
        report("verification 'test' without acceptance criteria")
    for expected, criterion in enumerate(req.criteria, start=1):
        if criterion.number != expected or criterion.id != f"{req.id}.{criterion.number}":
            wanted = f"{req.id}.{expected}"
            report(
                f"criterion {criterion.id} numbered {criterion.number}: expected {wanted}",
                criterion.line,
            )


class _Report(Protocol):  # typing helper for the closures above
    def __call__(self, message: str, line: int | None = None) -> None: ...


def _check_file_name(
    path: Path, rel: str, parsed: list[Requirement], config: Config
) -> list[Finding]:
    match = _AREA_FILE.match(path.name)
    if not match:
        return [finding("T003", rel, 1, "file name not <TYPE>-<area>00-<topic>.md")]
    findings: list[Finding] = []
    pattern = id_pattern(config)
    for req in parsed:
        m = pattern.match(req.id)
        if m and (m["type"] != match["type"] or m["num"][0] != match["area"]):
            findings.append(
                finding("T003", rel, req.line, f"{req.id}: area does not match file {path.name}")
            )
    return findings


def check_text_references(reqset: RequirementSet, config: Config) -> list[Finding]:
    """Ids quoted in requirement texts must exist (T001) and not be deprecated (T002).

    Requirements: AYI-FUN-130
    """
    pattern = reference_pattern(config)
    criteria = reqset.criteria
    findings: list[Finding] = []
    for req in reqset.requirements.values():
        texts = [(f.value, f.line) for name, f in req.fields.items() if name != "Parent"]
        texts += [(c.text, c.line) for c in req.criteria]
        for text, line in texts:
            for ref in pattern.findall(text):
                findings.extend(resolve_reference(ref, req.path, line, reqset, criteria, req))
    return findings


def resolve_reference(
    ref: str,
    path: str,
    line: int,
    reqset: RequirementSet,
    criteria: dict[str, Criterion],
    source: Requirement | None = None,
) -> list[Finding]:
    """Check one referenced id: unknown → T001, deprecated target → T002.

    Requirements: AYI-FUN-130
    """
    target_id = ref.split(".")[0]
    target = reqset.requirements.get(target_id)
    if target is None or ("." in ref and ref not in criteria):
        return [finding("T001", path, line, f"unknown reference {ref}")]
    if target.status == "deprecated" and (source is None or source.status != "deprecated"):
        return [finding("T002", path, line, f"reference to deprecated {target_id}")]
    return []
