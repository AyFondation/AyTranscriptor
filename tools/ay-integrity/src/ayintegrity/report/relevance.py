"""
version: 3
path: tools/ay-integrity/src/ayintegrity/report/relevance.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-600, AYI-FUN-610, AYI-FUN-620, AYI-FUN-630, AYI-FUN-640, AYI-FUN-310
Description: is each requirement's code verified by its own tests? Per test: executed
             functions (lines inside function bodies only, so imports prove nothing); per
             function: executing tests. Gates: T012 failing test, T013 no functional test,
             T030 unproven trace (static tests excepted), T031 incidental coverage, T040
             component threshold, T041 markers.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from ayintegrity.core.findings import Finding
from ayintegrity.core.rules import finding
from ayintegrity.core.testrun import TestResult, TestRun
from ayintegrity.extractors.base import CodeUnit
from ayintegrity.trace.links import Trace

RAN = ("passed", "failed", "xpassed")
LEVELS = ("unit", "integration", "functional")
OWN, INCIDENTAL, UNCOVERED, UNMEASURED = "own tests", "incidental", "not covered", "not measured"


@dataclass
class UnitCoverage:
    """A function or method with its effective references and the tests that ran it.

    Requirements: AYI-FUN-630, AYI-FUN-650
    """

    unit: CodeUnit
    refs: list[str]
    tests: list[str] = field(default_factory=list)
    status: str = UNMEASURED
    inherited: bool = False  # refs of its class or file: it serves at least one of them


@dataclass
class ComponentCoverage:
    """Line + branch coverage of one component.

    Requirements: AYI-FUN-640
    """

    name: str
    minimum: int
    covered: int
    total: int
    uncovered_by_requirement: list[tuple[str, int]] = field(default_factory=list)

    @property
    def percent(self) -> float:
        """(covered lines + covered branches) / (lines + branches), in %.

        Requirements: AYI-FUN-640
        """
        return 100.0 * self.covered / self.total if self.total else 100.0


@dataclass
class Relevance:
    """Result of the analysis.

    Requirements: AYI-FUN-600
    """

    trace: Trace
    run: TestRun
    units: dict[str, UnitCoverage] = field(default_factory=dict)
    components: list[ComponentCoverage] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)


def _requirement_of(criterion: str) -> str:
    return criterion.rsplit(".", 1)[0]


def _in(rel: str, roots: list[str]) -> bool:
    return any(rel == r or rel.startswith(r.rstrip("/") + "/") for r in roots)


def _location(trace: Trace, test: TestResult) -> tuple[str, int]:
    for case in trace.tests:
        if case.nodeid == test.base:
            return case.path, case.line
    return test.nodeid.split("::")[0], 1


def analyse(trace: Trace, run: TestRun) -> Relevance:
    """Link executed lines to functions and requirements; compute every gate.

    Requirements: AYI-FUN-600
    """
    rel = Relevance(trace, run)
    file_refs = {u.path: u.refs for u in trace.units if u.kind == "file"}
    by_file: dict[str, list[CodeUnit]] = defaultdict(list)
    for unit in trace.units:
        if unit.kind in ("function", "method"):  # JS ones have no body: never measured
            own = (
                unit.refs or unit.inherited or ([] if unit.public else file_refs.get(unit.path, []))
            )
            rel.units[unit.label] = UnitCoverage(unit, list(own), inherited=not unit.refs)
            by_file[unit.path].append(unit)

    executed: dict[str, set[str]] = defaultdict(set)  # test nodeid -> unit labels
    for test in run.tests:
        for path, lines in test.lines.items():
            for unit in by_file.get(path, []):
                if any(unit.owns_line(line) for line in lines):
                    executed[test.nodeid].add(unit.label)
                    rel.units[unit.label].tests.append(test.nodeid)

    claims = {t.nodeid: {_requirement_of(c) for c in t.criteria} for t in run.tests}
    for item in rel.units.values():
        item.tests.sort()
        if item.unit.path not in run.files:
            item.status = UNMEASURED
        elif not item.tests:
            item.status = UNCOVERED
        elif any(_owns(trace, claims[t], x) for t in item.tests for x in item.refs):
            item.status = OWN
        else:
            item.status = INCIDENTAL

    rel.findings += _t012(trace, run)
    rel.findings += _t013(trace, run)
    rel.findings += _t030(rel, executed, claims)
    rel.findings += _t031(rel, claims)
    rel.findings += _t041(trace, run)
    rel.findings += _t040(rel)
    return rel


def _owns(trace: Trace, claimed: set[str], req_id: str) -> bool:
    """A test claiming a criterion of `req_id` or of one of its descendants."""
    return bool(claimed & set(trace.reqset.descendants(req_id)))


def _enforced(trace: Trace, req_id: str) -> bool:
    req = trace.reqset.requirements.get(req_id)
    return req is not None and trace.is_enforced(req)


def _t012(trace: Trace, run: TestRun) -> list[Finding]:
    failing: dict[str, list[str]] = defaultdict(list)
    for test in run.tests:
        if test.outcome in ("failed", "error"):
            for claimed in test.criteria:
                failing[claimed].append(test.nodeid)
    findings = []
    for crit_id, nodeids in sorted(failing.items()):
        crit = trace.reqset.criteria.get(crit_id)
        if crit and _enforced(trace, crit.requirement_id):
            findings.append(
                finding(
                    "T012", crit.path, crit.line, f"{crit_id}: failing {', '.join(sorted(nodeids))}"
                )
            )
    return findings


def _t013(trace: Trace, run: TestRun) -> list[Finding]:
    functional = [
        {_requirement_of(c) for c in t.criteria} for t in run.tests if "functional" in t.levels
    ]
    findings = []
    for rid, req in sorted(trace.reqset.requirements.items()):
        if rid.split("-")[1:2] != ["FUN"] or req.parent or not trace.is_enforced(req):
            continue
        if not any(_owns(trace, claimed, rid) for claimed in functional):
            findings.append(
                finding(
                    "T013", req.path, req.line, f"{rid}: no functional test of it or a descendant"
                )
            )
    return findings


def _t030(
    rel: Relevance, executed: dict[str, set[str]], claims: dict[str, set[str]]
) -> list[Finding]:
    trace = rel.trace
    measurable: dict[str, bool] = {}
    findings = []
    for test in rel.run.tests:
        if test.outcome not in RAN or test.static:  # static: inspects files by design
            continue
        ran_refs = {r for label in executed[test.nodeid] for r in rel.units[label].refs}
        for req_id in sorted(claims[test.nodeid]):
            tested = trace.reqset.requirements[req_id].verification == "test"
            if not tested or not _enforced(trace, req_id):
                continue
            scope = set(trace.reqset.descendants(req_id))
            if req_id not in measurable:
                measurable[req_id] = any(
                    u.status != UNMEASURED and scope & set(u.refs) for u in rel.units.values()
                )
            if measurable[req_id] and not scope & ran_refs:
                path, line = _location(trace, test)
                findings.append(
                    finding(
                        "T030",
                        path,
                        line,
                        f"{test.nodeid} claims {req_id} but executes no code of it or a descendant",
                    )
                )
    return findings


def _t031(rel: Relevance, claims: dict[str, set[str]]) -> list[Finding]:
    findings = []
    for label, item in sorted(rel.units.items()):
        if not item.tests:
            continue
        enforced = [r for r in item.refs if _enforced(rel.trace, r)]
        # Own references are checked one by one; inherited ones (class or file) as a group.
        groups = [enforced] if item.inherited and enforced else [[r] for r in enforced]
        for group in groups:
            if not any(_owns(rel.trace, claims[t], r) for t in item.tests for r in group):
                shown = ", ".join(item.tests[:3]) + (" …" if len(item.tests) > 3 else "")
                findings.append(
                    finding(
                        "T031",
                        item.unit.path,
                        item.unit.line,
                        f"{label} ({', '.join(group)}) is executed only by tests of other "
                        f"requirements: {shown}",
                    )
                )
    return findings


def _t041(trace: Trace, run: TestRun) -> list[Finding]:
    findings = []
    for test in run.tests:
        problems = []
        if len(test.levels) != 1:
            found = ", ".join(test.levels) or "none"
            problems.append(f"{len(test.levels)} level markers ({found}), expected exactly one")
        if not test.criteria:
            problems.append("no req marker")
        if problems:
            path, line = _location(trace, test)
            findings.append(finding("T041", path, line, f"{test.nodeid}: {'; '.join(problems)}"))
    return findings


def _t040(rel: Relevance) -> list[Finding]:
    findings = []
    config = rel.trace.config
    for name, component in sorted(config.components.items()):
        roots = list(component["paths"])
        files = {p: f for p, f in rel.run.files.items() if _in(p, roots)}
        if not files:
            continue
        covered = sum(f.covered_lines + f.covered_branches for f in files.values())
        total = sum(f.statements + f.branches for f in files.values())
        missing: Counter[str] = Counter()
        for path, cov in files.items():
            units = [u for u in rel.units.values() if u.unit.path == path]
            for line in cov.missing:
                owners = [u for u in units if u.unit.owns_line(line)]
                reqs = (owners[0].refs or ["(no reference)"]) if owners else ["(no function)"]
                for req_id in reqs:
                    missing[req_id] += 1
        top = sorted(missing.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
        comp = ComponentCoverage(name, int(component["coverage_min"]), covered, total, top)
        rel.components.append(comp)
        if comp.percent < comp.minimum:
            detail = ", ".join(f"{r} ({n} lines)" for r, n in top) or "—"
            findings.append(
                finding(
                    "T040",
                    roots[0],
                    1,
                    f"component {name}: {comp.percent:.1f} % < {comp.minimum} % (lines + branches);"
                    f" most uncovered: {detail}",
                )
            )
    return findings
