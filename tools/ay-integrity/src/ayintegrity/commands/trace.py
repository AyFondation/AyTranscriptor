"""
version: 4
path: tools/ay-integrity/src/ayintegrity/commands/trace.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-100, AYI-FUN-140, AYI-FUN-200, AYI-FUN-250, AYI-FUN-260, AYI-FUN-300,
              AYI-TEC-160
Description: `ayintegrity trace` — requirement checks; unless `--format-only`, links to code
             and tests (T001/T002/T010/T011/T020), matrix written or checked (`--check`,
             T050); summary and requirement subtree with its code and tests (`--req`);
             requirements and tests touched by the changes since a git reference (`--diff`).
"""

import json
from dataclasses import dataclass, field

from ayintegrity.core.config import Config
from ayintegrity.core.findings import Finding, apply_severities
from ayintegrity.core.requirements import RequirementSet, load_requirements
from ayintegrity.core.rules import finding
from ayintegrity.core.testrun import read_testrun
from ayintegrity.trace.diff import read_changes, render_touched, touched
from ayintegrity.trace.links import Trace, build_trace
from ayintegrity.trace.matrix import render_matrix


@dataclass
class TraceResult:
    """Outcome of `trace`: findings plus requested views.

    Requirements: AYI-FUN-100
    """

    findings: list[Finding]
    requirements: RequirementSet
    trace: Trace | None = None
    output: list[str] = field(default_factory=list)


def run_trace(
    config: Config,
    *,
    format_only: bool = False,
    summary: bool = False,
    req: str | None = None,
    as_json: bool = False,
    check: bool = False,
    diff: str | None = None,
) -> TraceResult:
    """Validate requirements, trace them to code and tests, write or check the matrix.

    Raises TestRunError when the recorded test run cannot be read, DiffError when the
    changes since `diff` cannot be read from git.

    Requirements: AYI-FUN-100, AYI-FUN-140, AYI-FUN-200, AYI-FUN-250, AYI-FUN-260, AYI-FUN-300,
    AYI-TEC-160
    """
    changes = read_changes(str(config.root), diff) if diff is not None else None
    reqset, findings = load_requirements(config)
    trace = None if format_only else build_trace(config, reqset, read_testrun(config))
    if trace is not None:
        findings = [*findings, *trace.findings, *_sync_matrix(trace, check)]
    result = TraceResult(apply_severities(findings, config.rules), reqset, trace)
    if summary:
        stats = reqset.stats()
        result.output.append(json.dumps(stats, indent=2) if as_json else render_stats(stats))
    if req is not None:
        result.output.append(render_req(reqset, trace, req, as_json))
    if changes is not None and diff is not None and trace is not None:
        result.output.append(render_touched(touched(trace, changes, diff), trace, as_json))
    return result


def _sync_matrix(trace: Trace, check: bool) -> list[Finding]:
    rel = str(trace.config.trace["matrix"])
    path = trace.config.root / rel
    fresh = render_matrix(trace)
    current = path.read_text(encoding="utf-8") if path.is_file() else None
    if check:
        if current != fresh:
            return [finding("T050", rel, 1, "matrix differs from a fresh one: run `trace`")]
        return []
    if current != fresh:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(fresh, encoding="utf-8")
    return []


def render_req(reqset: RequirementSet, trace: Trace | None, req_id: str, as_json: bool) -> str:
    """A requirement and its descendants, with their code and tests when traced.

    Requirements: AYI-FUN-140, AYI-FUN-260
    """
    subtree = reqset.descendants(req_id)
    code = {rid: sorted(trace.code_by_req.get(rid, [])) for rid in subtree} if trace else {}
    tests = (
        {
            c.id: sorted(t.nodeid for t in trace.tests_by_criterion.get(c.id, []))
            for rid in subtree
            for c in reqset.requirements[rid].criteria
        }
        if trace
        else {}
    )
    if as_json:
        data: dict[str, object] = {"req": req_id, "descendants": subtree}
        if trace:
            data |= {"code": code, "tests": tests}
        return json.dumps(data, indent=2, ensure_ascii=False)
    if not subtree:
        return f"unknown requirement {req_id}"
    lines: list[str] = []
    for rid in subtree:
        requirement = reqset.requirements[rid]
        state = f"  {trace.state(rid)}" if trace else ""
        lines.append(f"{rid}  {requirement.title}{state}")
        lines.extend(f"    code  {label}" for label in code.get(rid, []))
        for crit in requirement.criteria:
            lines.extend(f"    test  {crit.id}  {nodeid}" for nodeid in tests.get(crit.id, []))
    return "\n".join(lines)


def render_stats(stats: dict[str, dict[str, int]]) -> str:
    """Human-readable counts.

    Requirements: AYI-FUN-140
    """
    lines = [
        f"{stats['total']['requirements']} requirements, {stats['total']['criteria']} criteria"
    ]
    for key in ("type", "area", "status", "priority"):
        values = ", ".join(f"{k}: {v}" for k, v in stats[key].items())
        lines.append(f"  {key:<9}{values}")
    return "\n".join(lines)
