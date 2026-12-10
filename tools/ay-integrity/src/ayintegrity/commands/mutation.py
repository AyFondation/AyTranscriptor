"""
version: 2
path: tools/ay-integrity/src/ayintegrity/commands/mutation.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-900, AYI-TEC-410
Description: `ayintegrity mutation` — mutation testing with mutmut (extra `mutation`) on
             `tool.ayintegrity.mutation.paths`, run in a temporary copy of the project (mutmut
             reads its configuration from the working directory: the copy gets a generated
             `[tool.mutmut]` section; nothing is written in the project). Every mutant that
             survives (tests pass) or that no test runs is reported as `T060` with file, line,
             mutation and the requirements of the mutated function (its own and inherited, or
             the file header's), and grouped per requirement. `T060` is a warning, an error
             when `mutation.blocking` is true.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from ayintegrity.core.config import Config, ConfigError
from ayintegrity.core.extras import require
from ayintegrity.core.findings import Finding, Severity
from ayintegrity.core.requirements import load_requirements
from ayintegrity.extractors.base import CodeUnit
from ayintegrity.trace.links import build_trace

SURVIVING = ("survived", "no tests")
_RESULT = re.compile(r"^\s*(?P<key>\S+): (?P<status>.+)$")
_IGNORED = (
    ".git", "mutants", ".ayintegrity", "__pycache__", ".venv", "venv", "node_modules",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", ".coverage",
)  # fmt: skip


class MutationError(Exception):
    """mutmut could not run the mutation testing (CLI exit code 2).

    Requirements: AYI-FUN-900
    """


@dataclass
class Mutant:
    """A mutant that no test killed.

    Requirements: AYI-FUN-900
    """

    key: str
    status: str
    path: str
    line: int
    mutation: str
    requirements: list[str] = field(default_factory=list)


@dataclass
class MutationResult:
    """Counts per status, surviving mutants and their findings.

    Requirements: AYI-FUN-900
    """

    counts: dict[str, int]
    mutants: list[Mutant]
    findings: list[Finding]

    def render(self) -> str:
        """Counts, then surviving mutants per requirement.

        Requirements: AYI-FUN-900
        """
        total = sum(self.counts.values())
        lines = [
            f"{total} mutant(s): "
            + ", ".join(f"{status} {n}" for status, n in sorted(self.counts.items()))
        ]
        by_req: dict[str, list[Mutant]] = {}
        for mutant in self.mutants:
            for rid in mutant.requirements or ["(no requirement)"]:
                by_req.setdefault(rid, []).append(mutant)
        for rid, mutants in sorted(by_req.items()):
            lines.append(f"{rid}: {len(mutants)} surviving")
            lines += [f"  {m.path}:{m.line} {m.status}: {m.mutation}" for m in mutants]
        return "\n".join(lines)


def run_mutation(config: Config) -> MutationResult:
    """Run mutmut on the configured paths and report the mutants no test killed.

    Requirements: AYI-FUN-900, AYI-TEC-410
    """
    require("mutmut", "mutation", "mutation testing (AYI-FUN-900)")
    paths = list(config.mutation["paths"])
    if not paths:
        raise ConfigError("tool.ayintegrity.mutation.paths: required for mutation testing")
    project = (config.root / "pyproject.toml").read_text(encoding="utf-8")
    if re.search(r"^\[tool\.mutmut\]", project, re.M):
        raise ConfigError(
            "[tool.mutmut]: remove it, ay-integrity generates it from tool.ayintegrity.mutation"
        )
    with tempfile.TemporaryDirectory(prefix="ayintegrity-mutation-") as tmp:
        copy = Path(tmp) / "project"
        shutil.copytree(config.root, copy, ignore=shutil.ignore_patterns(*_IGNORED))
        section = (
            "\n[tool.mutmut]\n"
            f"source_paths = {json.dumps(paths)}\n"
            # the whole project beside the mutants: tests read data files, a served UI, files
            # inspected by static tests
            f"also_copy = {json.dumps(_top_levels(copy))}\n"
            'pytest_add_cli_args = ["-p", "no:cacheprovider"]\n'  # markers need our plugin
            f"pytest_add_cli_args_test_selection = {json.dumps(list(config.trace['test_paths']))}\n"
        )
        (copy / "pyproject.toml").write_text(project + section, encoding="utf-8")
        _mutmut(copy, "run")
        statuses = parse_results(_mutmut(copy, "results", "--all", "true"))
        spans = _lines(copy / "mutants")
        mutants = [
            Mutant(key, status, *spans.get(key, ("?", 1)), _mutation(copy, key))
            for key, status in sorted(statuses.items())
            if status in SURVIVING
        ]
    _attach_requirements(config, mutants)
    severity = Severity.ERROR if config.mutation["blocking"] else Severity.WARNING
    findings = [
        Finding(
            "T060",
            severity,
            m.path,
            m.line,
            f"{m.status} mutant `{m.key}`: {m.mutation} "
            f"(requirements: {', '.join(m.requirements) or '—'})",
        )
        for m in mutants
    ]
    counts: dict[str, int] = {}
    for status in statuses.values():
        counts[status] = counts.get(status, 0) + 1
    return MutationResult(counts, mutants, findings)


def _mutmut(cwd: Path, *args: str) -> str:
    run = subprocess.run(
        [sys.executable, "-m", "mutmut", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if run.returncode != 0:
        output = (run.stdout + run.stderr).strip().splitlines()[-15:]
        raise MutationError(f"mutmut {args[0]} failed:\n" + "\n".join(output))
    return run.stdout


def _top_levels(project: Path) -> list[str]:
    """Top-level entries of the project copy (mutmut copies a nested file without creating its
    folder, so only top-level entries are given)."""
    return sorted(p.name for p in project.iterdir() if p.name != "mutants")


def parse_results(text: str) -> dict[str, str]:
    """`mutmut results --all true` lines `<mutant>: <status>` as a mapping.

    Requirements: AYI-FUN-900
    """
    return {m["key"]: m["status"].strip() for m in map(_RESULT.match, text.splitlines()) if m}


def _lines(mutants_dir: Path) -> dict[str, tuple[str, int]]:
    """File and first line of every mutant, from mutmut's `.meta` files."""
    found: dict[str, tuple[str, int]] = {}
    for meta in sorted(mutants_dir.rglob("*.meta")):
        rel = meta.relative_to(mutants_dir).as_posix().removesuffix(".meta")
        data = json.loads(meta.read_text(encoding="utf-8"))
        for key, span in data.get("source_span_by_key", {}).items():
            found[key] = (rel, int(span[0]))
    return found


def _mutation(cwd: Path, key: str) -> str:
    """`removed → added` lines of the mutant's diff (`mutmut show`)."""
    diff = _mutmut(cwd, "show", key).splitlines()
    removed = [d[1:].strip() for d in diff if d.startswith("-") and not d.startswith("---")]
    added = [d[1:].strip() for d in diff if d.startswith("+") and not d.startswith("+++")]
    return f"{' / '.join(removed) or '∅'} → {' / '.join(added) or '∅'}"


def _attach_requirements(config: Config, mutants: list[Mutant]) -> None:
    reqset, _findings = load_requirements(config)
    units: dict[str, list[CodeUnit]] = {}
    for unit in build_trace(config, reqset).units:
        units.setdefault(unit.path, []).append(unit)
    for mutant in mutants:
        mine = units.get(mutant.path, [])
        around = [u for u in mine if u.body and u.line <= mutant.line <= u.body[1]]
        inner = min(around, key=lambda u: (u.body[1] - u.line) if u.body else 0, default=None)
        header = [rid for u in mine if u.kind == "file" for rid in u.refs]
        own = [*inner.refs, *inner.inherited] if inner is not None else []
        mutant.requirements = sorted(set(own or header))
