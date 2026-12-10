"""
version: 5
path: tools/ay-integrity/src/ayintegrity/trace/links.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-200, AYI-FUN-230, AYI-FUN-240, AYI-FUN-350, AYI-TEC-230, AYI-TEC-120,
  AYI-FUN-280
Description: requirement ↔ code ↔ test links from static extraction; gaps T010 (not
             implemented), T011 (criterion without test), T020 (orphan code); states, using
             the test-run outcomes when pytest has recorded one. Code is read by the
             extractors of each file (component `extractors`, else the defaults by suffix);
             their graph nodes and edges are kept for `graph`.
"""

from dataclasses import dataclass, field

from ayintegrity.core.config import Config
from ayintegrity.core.findings import Finding
from ayintegrity.core.references import (
    check_ids,
    file_kind,
    header_references,
    is_excluded,
    walk_files,
)
from ayintegrity.core.requirements import Requirement, RequirementSet
from ayintegrity.core.rules import finding
from ayintegrity.core.testrun import TestResult, TestRun
from ayintegrity.extractors import python
from ayintegrity.extractors.base import CodeUnit, Edge, ExtractOptions, Node, TestCase
from ayintegrity.extractors.registry import DEFAULTS, load_extractor

VERIFIED, PARTIAL, MISSING, PAUSED = "✅", "⚠", "❌", "⏸"


@dataclass
class Trace:
    """Links and gaps of one project.

    Requirements: AYI-FUN-200
    """

    reqset: RequirementSet
    config: Config
    units: list[CodeUnit] = field(default_factory=list)
    tests: list[TestCase] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    code_by_req: dict[str, list[str]] = field(default_factory=dict)
    tests_by_criterion: dict[str, list[TestCase]] = field(default_factory=dict)
    run: TestRun | None = None
    results: dict[str, list[TestResult]] = field(default_factory=dict)
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    _implementers: dict[str, list[str]] = field(default_factory=dict, repr=False)

    def is_enforced(self, req: Requirement) -> bool:
        """Approved and of an enforced priority.

        Requirements: AYI-FUN-230, AYI-TEC-230
        """
        return req.status == "approved" and req.priority in self.config.enforce_priorities

    def implementers(self, req_id: str) -> list[str]:
        """Code referencing the requirement or one of its descendants.

        Requirements: AYI-FUN-230
        """
        if req_id not in self._implementers:
            labels = {
                label
                for rid in self.reqset.descendants(req_id)
                for label in self.code_by_req.get(rid, [])
            }
            self._implementers[req_id] = sorted(labels)
        return self._implementers[req_id]

    def raw_state(self, req_id: str) -> str:
        """State ignoring enforcement: ✅ / ⚠ / ❌.

        Requirements: AYI-FUN-250
        """
        req = self.reqset.requirements[req_id]
        if not self.implementers(req_id):
            return MISSING
        if req.verification == "test" and any(not self._verified(c.id) for c in req.criteria):
            return PARTIAL
        return VERIFIED

    def outcomes(self, nodeid: str) -> list[str]:
        """Outcomes of a test (one per parameter set); empty when not run.

        Requirements: AYI-FUN-220, AYI-FUN-350
        """
        return [r.outcome for r in self.results.get(nodeid, [])]

    def _verified(self, criterion_id: str) -> bool:
        """Has a test; with a test run: one passed and none failed (skipped never verify)."""
        tests = self.tests_by_criterion.get(criterion_id, [])
        if self.run is None:
            return bool(tests)
        outcomes = [o for t in tests for o in self.outcomes(t.nodeid)]
        return "passed" in outcomes and not {"failed", "error"} & set(outcomes)

    def state(self, req_id: str) -> str:
        """State shown in the matrix: ⏸ when not enforced, else the raw state.

        Requirements: AYI-FUN-250
        """
        req = self.reqset.requirements[req_id]
        return self.raw_state(req_id) if self.is_enforced(req) else PAUSED

    def criterion_state(self, criterion_id: str) -> str:
        """✅ tested (or verified otherwise) / ⚠ no test / ❌ not implemented / ⏸.

        Requirements: AYI-FUN-250
        """
        req = self.reqset.requirements[self.reqset.criteria[criterion_id].requirement_id]
        if not self.is_enforced(req):
            return PAUSED
        if not self.implementers(req.id):
            return MISSING
        if req.verification == "test" and not self._verified(criterion_id):
            return PARTIAL
        return VERIFIED


def build_trace(config: Config, reqset: RequirementSet, run: TestRun | None = None) -> Trace:
    """Extract code and test references, link them and compute the gaps.

    Requirements: AYI-FUN-200, AYI-FUN-350
    """
    trace = Trace(reqset, config, run=run)
    for result in run.tests if run else []:
        trace.results.setdefault(result.base, []).append(result)
    _extract_code(trace)
    _extract_tests(trace)
    trace.findings.extend(_gaps(trace))
    return trace


def _read(config: Config, rel: str) -> str:
    return (config.root / rel).read_text(encoding="utf-8", errors="replace")


def _link(trace: Trace, ids: list[str], label: str) -> None:
    for rid in ids:
        if rid in trace.reqset.requirements:
            labels = trace.code_by_req.setdefault(rid, [])
            if label not in labels:
                labels.append(label)


def extraction_plan(config: Config, files: list[str]) -> dict[str, list[str]]:
    """Files read by each extractor: those of a component naming extractors go to them (by
    suffix); every other file goes to the default extractor of its suffix.

    Requirements: AYI-TEC-120
    """
    suffixes = {name: load_extractor(name).suffixes for name in DEFAULTS}
    components = [c for c in config.components.values() if c["extractors"]]
    for component in components:
        for name in component["extractors"]:
            suffixes.setdefault(name, load_extractor(name).suffixes)
    plan: dict[str, list[str]] = {}
    for rel in files:
        names = [
            name
            for component in components
            if any(rel == p or rel.startswith(p.rstrip("/") + "/") for p in component["paths"])
            for name in component["extractors"]
        ] or list(DEFAULTS)
        for name in dict.fromkeys(names):
            if rel.endswith(suffixes[name]):
                plan.setdefault(name, []).append(rel)
    return dict(sorted(plan.items()))


def _extract_units(trace: Trace, files: list[str]) -> dict[str, list[CodeUnit]]:
    config = trace.config
    options = ExtractOptions(
        str(config.trace["code_keyword"]),
        str(config.trace["js_tag"]),
        str(config.root),
        str(config.contracts["openapi_file"] or ""),
        str(config.contracts["api_client"] or ""),
    )
    by_file: dict[str, list[CodeUnit]] = {}
    for name, rels in extraction_plan(config, files).items():
        extraction = load_extractor(name).extract({r: _read(config, r) for r in rels}, options)
        for unit in extraction.units:
            by_file.setdefault(unit.path, []).append(unit)
        trace.nodes += extraction.nodes
        trace.edges += extraction.edges
        trace.findings += [finding("T020", p, line, msg) for p, line, msg in extraction.errors]
    return by_file


def _extract_code(trace: Trace) -> None:
    config = trace.config
    header_field = str(config.trace["header_field"])
    exclude = list(config.trace["exclude"])
    named = list(config.trace["header_files"])
    files = walk_files(config, list(config.trace["code_paths"]))
    extracted = _extract_units(trace, files)

    def readable(rel: str) -> bool:
        return file_kind(rel.rsplit("/", 1)[-1], named) is not None or rel in extracted

    for root in config.trace["code_paths"]:  # a path nothing can be read from (AYI-FUN-280.2)
        if not any(readable(rel) for rel in walk_files(config, [root])):
            message = f"code path {root} holds no file whose references can be read"
            trace.findings.append(finding("T021", root, 1, message))
    for rel in files:
        if not readable(rel):
            continue
        text = _read(config, rel)
        if not text.strip():
            continue
        header_ids, header_line = header_references(text, header_field)
        file_unit = CodeUnit(rel, "file", rel, header_line or 1, True, header_ids)
        trace.findings.extend(
            check_ids(
                header_ids, rel, file_unit.line, trace.reqset, config, criteria_expected=False
            )
        )
        units = extracted.get(rel, [])
        for unit in (u for u in units if u.kind == "module"):
            file_unit.node = unit.node
            file_unit.refs = [*file_unit.refs, *(r for r in unit.refs if r not in file_unit.refs)]
            trace.findings.extend(
                check_ids(unit.refs, rel, 1, trace.reqset, config, criteria_expected=False)
            )
        units = [u for u in units if u.kind != "module"]
        excluded = is_excluded(rel, exclude)
        if not file_unit.refs and not excluded:
            trace.findings.append(finding("T020", rel, 1, "file without requirement reference"))
        _link(trace, file_unit.refs, file_unit.label)
        trace.units.append(file_unit)
        for unit in units:
            trace.findings.extend(
                check_ids(unit.refs, rel, unit.line, trace.reqset, config, criteria_expected=False)
            )
            if unit.public and not unit.refs and not unit.inherited and not excluded:
                trace.findings.append(
                    finding(
                        "T020",
                        rel,
                        unit.line,
                        f"public {unit.kind} {unit.qualname} without requirement reference",
                    )
                )
            _link(trace, unit.refs, unit.label)
            trace.units.append(unit)


def _is_test_file(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))


def _extract_tests(trace: Trace) -> None:
    config = trace.config
    marker = str(config.trace["test_marker"])
    criteria = trace.reqset.criteria
    for rel in walk_files(config, list(config.trace["test_paths"])):
        if not _is_test_file(rel):
            continue
        try:
            cases, unreadable = python.collect_tests(
                python.parse(_read(config, rel), rel), rel, marker
            )
        except python.ParseError as exc:
            trace.findings.append(finding("T041", rel, 1, f"cannot parse test file: {exc}"))
            continue
        for line in unreadable:
            trace.findings.append(
                finding("T001", rel, line, f"{marker} marker argument is not a string literal")
            )
        for case in cases:
            trace.findings.extend(
                check_ids(
                    case.criteria, rel, case.line, trace.reqset, config, criteria_expected=True
                )
            )
            for crit in dict.fromkeys(case.criteria):
                if crit in criteria:
                    trace.tests_by_criterion.setdefault(crit, []).append(case)
            trace.tests.append(case)


def _gaps(trace: Trace) -> list[Finding]:
    findings: list[Finding] = []
    for rid in sorted(trace.reqset.requirements):
        req = trace.reqset.requirements[rid]
        if not trace.is_enforced(req):
            continue
        if not trace.implementers(rid):
            findings.append(
                finding(
                    "T010",
                    req.path,
                    req.line,
                    f"{rid} ({req.priority}) is not implemented: no code references it "
                    "or a descendant",
                )
            )
        if req.verification == "test":
            for crit in req.criteria:
                if not trace.tests_by_criterion.get(crit.id):
                    findings.append(finding("T011", crit.path, crit.line, f"{crit.id} has no test"))
    return findings
