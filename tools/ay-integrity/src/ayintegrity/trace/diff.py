"""
version: 1
path: tools/ay-integrity/src/ayintegrity/trace/diff.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-260
Description: `trace --diff <git-ref>` — what a change touches. Changed lines come from git (the
             working tree against the reference: committed, staged and unstaged changes, plus
             untracked files, which count as changed throughout). A changed code line belongs to
             the innermost function or method around it (its own and inherited requirements;
             a private helper without any: the file's), else to the file header's. A changed
             test line belongs to the test function around it, else (imports, helpers,
             fixtures) to every test of the file.
             Tests to run: tests of a touched requirement or of its descendants, changed
             tests, and tests whose last recorded run executed a changed line.
"""

import ast
import json
import re
import subprocess
from dataclasses import dataclass, field

from ayintegrity.extractors.base import CodeUnit, TestCase
from ayintegrity.trace.links import Trace

_FILE = re.compile(r"^\+\+\+ (?:b/(?P<path>.+)|/dev/null)$")
_OLD = re.compile(r"^--- (?:a/(?P<path>.+)|/dev/null)$")
_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(?P<start>\d+)(?:,(?P<count>\d+))? @@")


class DiffError(Exception):
    """git is missing, the project is not in a repository, or the reference is unknown (CLI
    exit code 2).

    Requirements: AYI-FUN-260
    """


@dataclass
class Changes:
    """Changed lines per project file (`None`: the whole file is new).

    Requirements: AYI-FUN-260
    """

    lines: dict[str, set[int] | None] = field(default_factory=dict)
    deleted: list[str] = field(default_factory=list)

    def touches(self, rel: str, first: int, last: int) -> bool:
        """A changed line of `rel` lies in `first..last`.

        Requirements: AYI-FUN-260
        """
        if rel not in self.lines:
            return False
        changed = self.lines[rel]
        return changed is None or any(first <= line <= last for line in changed)


@dataclass
class Touched:
    """Requirements and tests a change touches.

    Requirements: AYI-FUN-260
    """

    ref: str
    changes: Changes
    code: dict[str, list[str]] = field(default_factory=dict)  # requirement → code labels
    tests: dict[str, list[str]] = field(default_factory=dict)  # requirement → changed tests
    to_run: list[str] = field(default_factory=list)


def _git(root: str, *args: str) -> str:
    try:
        run = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    except OSError as exc:
        raise DiffError(f"git cannot run: {exc}") from exc
    if run.returncode != 0:
        raise DiffError(f"git {' '.join(args[:2])}: {run.stderr.strip()}")
    return run.stdout


def read_changes(root: str, ref: str) -> Changes:
    """Changed lines of the working tree against `ref`, paths relative to `root`.

    Requirements: AYI-FUN-260
    """
    _git(root, "rev-parse", "--verify", f"{ref}^{{commit}}")
    diff = _git(root, "diff", "--unified=0", "--no-color", "--no-ext-diff", "--relative", ref)
    changes = parse_diff(diff)
    for rel in _git(root, "ls-files", "--others", "--exclude-standard").splitlines():
        changes.lines[rel] = None  # paths relative to `root` (the working directory)
    return changes


def parse_diff(text: str) -> Changes:
    """Changed lines of a unified diff with no context (`git diff -U0`); a pure deletion marks
    the line after it.

    Requirements: AYI-FUN-260
    """
    changes = Changes()
    current: str | None = None
    old: str | None = None
    for line in text.splitlines():
        if match := _OLD.match(line):
            old = match["path"]
        elif match := _FILE.match(line):
            current = match["path"]
            if current is None and old is not None:
                changes.deleted.append(old)
        elif (match := _HUNK.match(line)) and current is not None:
            start, count = int(match["start"]), int(match["count"] or "1")
            changed = changes.lines.setdefault(current, set())
            if changed is not None:
                changed.update(range(start, start + count) if count else [max(start, 1)])
    return changes


def _innermost(units: list[CodeUnit], line: int) -> CodeUnit | None:
    around = [u for u in units if u.body is not None and u.line <= line <= u.body[1]]
    return min(around, key=lambda u: u.body[1] - u.line if u.body else 0, default=None)


def _test_spans(text: str) -> dict[str, tuple[int, int]]:
    """Line span of each test function (`Class.test` for methods) of a Python test file."""
    spans: dict[str, tuple[int, int]] = {}
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return spans
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            members = [(f"{node.name}.", item) for item in node.body]
        else:
            members = [("", node)]
        for prefix, item in members:
            if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef) and item.name.startswith(
                "test"
            ):
                first = min([item.lineno, *(d.lineno for d in item.decorator_list)])
                spans[prefix + item.name] = (first, item.end_lineno or item.lineno)
    return spans


def touched(trace: Trace, changes: Changes, ref: str) -> Touched:
    """Requirements whose code or tests changed, and the tests to run.

    Requirements: AYI-FUN-260
    """
    result = Touched(ref, changes)
    by_path: dict[str, list[CodeUnit]] = {}
    for unit in trace.units:
        by_path.setdefault(unit.path, []).append(unit)
    for rel, units in sorted(by_path.items()):
        if rel not in changes.lines:
            continue
        lines = changes.lines[rel]
        chosen: list[CodeUnit] = []
        if lines is None:  # a new file: everything in it
            chosen = [u for u in units if u.kind != "module"]
        for line in sorted(lines or []):
            inner = _innermost(units, line)
            chosen += [inner] if inner is not None else [u for u in units if u.kind == "file"]
        header_ids = [rid for u in units if u.kind == "file" for rid in u.refs]
        for item in chosen:
            for rid in [*item.refs, *item.inherited] or header_ids:  # private: the file's
                if rid in trace.reqset.requirements:
                    labels = result.code.setdefault(rid, [])
                    if item.label not in labels:
                        labels.append(item.label)
    changed_tests = _changed_tests(trace, changes)
    for test in changed_tests:
        for criterion in test.criteria:
            rid = criterion.rsplit(".", 1)[0]
            if rid in trace.reqset.requirements:
                nodeids = result.tests.setdefault(rid, [])
                if test.nodeid not in nodeids:
                    nodeids.append(test.nodeid)
    touched_ids = {
        rid
        for touched_id in set(result.code) | set(result.tests)
        for rid in trace.reqset.descendants(touched_id)
    }
    run: set[str] = {t.nodeid for t in changed_tests}
    run |= {
        t.nodeid for t in trace.tests if any(c.rsplit(".", 1)[0] in touched_ids for c in t.criteria)
    }
    for results in trace.results.values():
        for recorded in results:
            if any(
                changes.touches(rel, line, line)
                for rel, executed in recorded.lines.items()
                for line in executed
            ):
                run.add(recorded.base)
    result.to_run = sorted(run)
    result.code = {k: sorted(v) for k, v in sorted(result.code.items())}
    result.tests = {k: sorted(v) for k, v in sorted(result.tests.items())}
    return result


def _changed_tests(trace: Trace, changes: Changes) -> list[TestCase]:
    found: list[TestCase] = []
    by_file: dict[str, list[TestCase]] = {}
    for test in trace.tests:
        by_file.setdefault(test.path, []).append(test)
    for rel, tests in by_file.items():
        if rel not in changes.lines:
            continue
        lines = changes.lines[rel]
        text = (trace.config.root / rel).read_text(encoding="utf-8", errors="replace")
        spans = _test_spans(text) if rel.endswith(".py") else {}
        inside: set[int] = set()
        for test in tests:
            name = test.nodeid.split("::", 1)[-1].replace("::", ".")
            span = spans.get(re.sub(r"\[.*\]$", "", name))
            if span is not None:
                inside.update(range(span[0], span[1] + 1))
                if changes.touches(rel, *span):
                    found.append(test)
        outside = lines is None or any(line not in inside for line in lines)
        if outside:  # imports, helpers, fixtures: every test of the file may change
            found.extend(t for t in tests if t not in found)
    return sorted(found, key=lambda t: t.nodeid)


def render_touched(touched_: Touched, trace: Trace, as_json: bool) -> str:
    """Text or JSON view of what a change touches.

    Requirements: AYI-FUN-260
    """
    if as_json:
        return json.dumps(
            {
                "ref": touched_.ref,
                "files": sorted(touched_.changes.lines),
                "deleted": sorted(touched_.changes.deleted),
                "code": touched_.code,
                "tests": touched_.tests,
                "to_run": touched_.to_run,
            },
            indent=2,
            ensure_ascii=False,
        )
    ids = sorted(set(touched_.code) | set(touched_.tests))
    lines = [f"Changes since {touched_.ref}: {len(touched_.changes.lines)} file(s)"]
    lines += [f"  deleted  {rel}" for rel in sorted(touched_.changes.deleted)]
    lines.append(f"Requirements touched ({len(ids)})")
    for rid in ids:
        lines.append(f"  {rid}  {trace.reqset.requirements[rid].title}")
        lines += [f"    code  {label}" for label in touched_.code.get(rid, [])]
        lines += [f"    test  {nodeid}" for nodeid in touched_.tests.get(rid, [])]
    lines.append(f"Tests to run ({len(touched_.to_run)})")
    lines += [f"  {nodeid}" for nodeid in touched_.to_run]
    return "\n".join(lines)
