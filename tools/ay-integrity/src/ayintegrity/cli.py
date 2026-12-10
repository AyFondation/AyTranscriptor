"""
version: 11
path: tools/ay-integrity/src/ayintegrity/cli.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-840, AYI-FUN-550, AYI-FUN-410, AYI-FUN-430, AYI-FUN-450, AYI-FUN-700,
              AYI-TEC-410, AYI-FUN-810, AYI-FUN-820, AYI-FUN-260, AYI-FUN-900, AYI-FUN-660
Description: command-line interface. Exit codes: 0 no error, 1 gate errors, 2 usage or
             configuration error, missing optional dependency. Findings printed as
             `<code> <severity> <path>:<line> <message>`.
             Commands: `trace` (requirements, code and test links, matrix), `report`
             (relevance of the recorded test run), `graph` (workflow graph), `contracts`
             (OpenAPI + JS contracts), `check` (static coherence gates), `mutation`
             (surviving mutants per requirement), `init` (adoption, Claude files) and `docs`.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from ayintegrity import __version__
from ayintegrity.architecture.layers import LayersError
from ayintegrity.commands.check import run_check
from ayintegrity.commands.contracts import run_contracts
from ayintegrity.commands.docs import TOPICS, DocsError, run_docs
from ayintegrity.commands.graph import UnknownRequirement, run_graph
from ayintegrity.commands.init import InitError, run_init
from ayintegrity.commands.mutation import MutationError, run_mutation
from ayintegrity.commands.report import DEFAULT_OUTPUT, run_report
from ayintegrity.commands.trace import run_trace
from ayintegrity.contracts.openapi import OpenAPIError
from ayintegrity.contracts.typecheck import TypeCheckError
from ayintegrity.core.config import ConfigError, load_config
from ayintegrity.core.extras import MissingExtra
from ayintegrity.core.findings import Finding, Severity, has_errors, to_json
from ayintegrity.core.testrun import TestRunError
from ayintegrity.trace.diff import DiffError

EXIT_OK, EXIT_GATE, EXIT_USAGE = 0, 1, 2


def build_parser() -> argparse.ArgumentParser:
    """Argument parser with one sub-command per command.

    Requirements: AYI-FUN-840
    """
    parser = argparse.ArgumentParser(
        prog="ayintegrity",
        description="Requirement traceability, contract coherence and relevant-test gates.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--root", type=Path, default=Path.cwd(), help="start directory (default: current)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    trace = sub.add_parser("trace", help="check requirements and their traceability")
    trace.add_argument("--format-only", action="store_true", help="only check requirement files")
    trace.add_argument(
        "--check", action="store_true", help="fail (T050) if the matrix file is out of date"
    )
    trace.add_argument("--summary", action="store_true", help="print requirement counts")
    trace.add_argument(
        "--req", metavar="ID", help="show a requirement, its descendants, their code and tests"
    )
    trace.add_argument(
        "--diff",
        metavar="GIT_REF",
        help="requirements whose code or tests changed since GIT_REF, and the tests to run",
    )
    trace.add_argument("--json", action="store_true", help="JSON output")

    rep = sub.add_parser("report", help="relevance of the recorded test run, with gates")
    rep.add_argument("--req", metavar="ID", help="limit the report to a requirement subtree")
    rep.add_argument(
        "--allow-partial", action="store_true", help="accept a partial test run (-k, -m, …)"
    )
    rep.add_argument("--output", metavar="FILE", help=f"Markdown report (default {DEFAULT_OUTPUT})")
    rep.add_argument("--json", action="store_true", help="findings as JSON")
    rep.add_argument(
        "--badges", metavar="DIR", help="also write shields.io badge data (JSON) into DIR"
    )

    contracts = sub.add_parser("contracts", help="generate openapi.json and contracts.js")
    contracts.add_argument(
        "--check", action="store_true", help="write nothing; R011 for each stale file"
    )
    contracts.add_argument("--json", action="store_true", help="findings as JSON")

    check = sub.add_parser("check", help="static coherence gates (contracts, layers)")
    check.add_argument("--json", action="store_true", help="findings as JSON")

    init = sub.add_parser("init", help="adopt ay-integrity in the project at --root")
    init.add_argument("--prefix", help="requirement id prefix (required on first run), e.g. XX")
    init.add_argument(
        "--code-path",
        action="append",
        default=[],
        metavar="PATH",
        help="code path for the configuration (repeatable; default src, app or .)",
    )
    init.add_argument("--force", action="store_true", help="replace existing files (backed up)")
    init.add_argument(
        "--update-claude",
        action="store_true",
        help="only refresh the Claude skills, rules and CLAUDE.md block",
    )

    mutation = sub.add_parser(
        "mutation", help="mutation testing (mutmut): surviving mutants per requirement"
    )
    mutation.add_argument("--json", action="store_true", help="JSON findings")

    graph = sub.add_parser("graph", help="workflow graph: JSON, Mermaid views, system SVG")
    graph.add_argument("--req", metavar="ID", help="print the Mermaid view of a requirement")

    docs = sub.add_parser("docs", help="print a shipped document")
    docs.add_argument("topic", nargs="?", choices=TOPICS, help="document to print")
    docs.add_argument("item", nargs="?", help="rule code, for the 'rules' topic")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return its exit code.

    Requirements: AYI-FUN-840, AYI-TEC-410
    """
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse: --help / --version → 0, usage error → 2
        return int(exc.code or 0)

    if args.command == "docs":
        try:
            print(run_docs(args.topic, args.item))
        except DocsError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return EXIT_USAGE
        return EXIT_OK

    if args.command == "init":
        return _init(args)

    try:
        config = load_config(args.root)
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if args.command in ("contracts", "check"):
        try:
            if args.command == "check":
                findings = run_check(config)
            else:
                made = run_contracts(config, check=args.check)
                findings = made.findings
                if not args.json:
                    for rel in made.written:
                        print(f"written   {rel}")
                    for rel in made.unchanged:
                        print(f"unchanged {rel}")
        except (OpenAPIError, LayersError, MissingExtra, ConfigError, TypeCheckError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return EXIT_USAGE
        report(findings, args.json)
        return EXIT_GATE if has_errors(findings) else EXIT_OK

    if args.command == "graph":
        try:
            drawn = run_graph(config, req=args.req)
        except (TestRunError, UnknownRequirement, MissingExtra) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return EXIT_USAGE
        if drawn.view is not None:
            print(drawn.view, end="")
        for rel in drawn.written:
            print(f"written   {rel}")
        for rel in drawn.unchanged:
            print(f"unchanged {rel}")
        for notice in drawn.notices:
            print(notice, file=sys.stderr)
        return EXIT_OK

    if args.command == "mutation":
        try:
            mutated = run_mutation(config)
        except (MutationError, MissingExtra, ConfigError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return EXIT_USAGE
        report(mutated.findings, args.json)
        if not args.json:
            print(mutated.render())
        return EXIT_GATE if has_errors(mutated.findings) else EXIT_OK

    if args.command == "report":
        try:
            outcome = run_report(
                config,
                req=args.req,
                allow_partial=args.allow_partial,
                output=args.output,
                badges=args.badges,
            )
        except TestRunError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return EXIT_USAGE
        report(outcome.findings, args.json)
        if not args.json:
            print(outcome.text)
        return EXIT_GATE if has_errors(outcome.findings) else EXIT_OK

    try:
        result = run_trace(
            config,
            format_only=args.format_only,
            summary=args.summary,
            req=args.req,
            as_json=args.json,
            check=args.check,
            diff=args.diff,
        )
    except (TestRunError, DiffError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    report(result.findings, args.json)
    for block in result.output:
        print(block)
    return EXIT_GATE if has_errors(result.findings) else EXIT_OK


def _init(args: argparse.Namespace) -> int:
    try:
        done = run_init(
            args.root,
            prefix=args.prefix,
            code_paths=args.code_path,
            force=args.force,
            update_claude=args.update_claude,
        )
    except (InitError, ConfigError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    for line in done.lines:
        print(line)
    for warning in done.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    return EXIT_OK


def report(findings: list[Finding], as_json: bool) -> None:
    """Print findings (text or JSON) and a one-line tally.

    Requirements: AYI-FUN-840
    """
    if as_json:
        print(to_json(findings))
        return
    for item in findings:
        print(item.format())
    errors = sum(f.severity is Severity.ERROR for f in findings)
    warnings = sum(f.severity is Severity.WARNING for f in findings)
    print(f"{errors} error(s), {warnings} warning(s)", file=sys.stderr)
