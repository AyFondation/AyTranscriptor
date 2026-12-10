"""
version: 2
path: tools/ay-integrity/src/ayintegrity/commands/report.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-600, AYI-FUN-650, AYI-FUN-350, AYI-FUN-660
Description: `ayintegrity report` — reads the recorded test run, analyses relevance, writes the
             Markdown report and returns the gate findings. Refuses a partial run unless
             `--allow-partial`. With `--badges DIR`, also the badge data (AYI-FUN-660).
"""

from dataclasses import dataclass
from pathlib import Path

from ayintegrity.core.config import Config
from ayintegrity.core.findings import Finding, apply_severities
from ayintegrity.core.requirements import load_requirements
from ayintegrity.core.testrun import TESTRUN_FILE, TestRunError, read_testrun
from ayintegrity.report.badges import badges as badge_data
from ayintegrity.report.badges import write_badges
from ayintegrity.report.relevance import analyse
from ayintegrity.report.render import render_markdown, render_text
from ayintegrity.trace.links import build_trace

DEFAULT_OUTPUT = ".ayintegrity/report.md"


@dataclass
class ReportResult:
    """Findings, terminal text and the written Markdown file.

    Requirements: AYI-FUN-650
    """

    findings: list[Finding]
    text: str
    markdown_path: Path


def run_report(
    config: Config,
    *,
    req: str | None = None,
    allow_partial: bool = False,
    output: str | None = None,
    badges: str | None = None,
) -> ReportResult:
    """Analyse the last test run. Raises TestRunError when it is missing or partial.

    Requirements: AYI-FUN-600, AYI-FUN-650, AYI-FUN-350, AYI-FUN-660
    """
    run = read_testrun(config)
    if run is None:
        raise TestRunError(f"no {TESTRUN_FILE}: run pytest first (ay-integrity plugin active)")
    if run.partial and not allow_partial:
        raise TestRunError(
            f"partial test run ({', '.join(run.partial_reasons)}): run the whole suite, "
            "or pass --allow-partial"
        )
    reqset, _format_findings = load_requirements(config)
    trace = build_trace(config, reqset, run)
    rel = analyse(trace, run)
    rel.findings = apply_severities(rel.findings, config.rules)
    req_ids = reqset.descendants(req) if req else sorted(reqset.requirements)
    path = config.root / (output or DEFAULT_OUTPUT)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_markdown(rel, req_ids), encoding="utf-8")
    if badges is not None:
        write_badges(config.root / badges, badge_data(rel, trace, rel.findings))
    return ReportResult(rel.findings, render_text(rel, req_ids), path)
