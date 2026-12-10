"""
version: 3
path: tools/ay-integrity/src/ayintegrity/core/references.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-210, AYI-FUN-220, AYI-FUN-240, AYI-FUN-280
Description: technology-neutral reference handling — id lists, file header field in every
             supported comment syntax, code / test reference resolution (T001, T002), globs.
"""

import re
from collections.abc import Sequence
from pathlib import PurePosixPath

from ayintegrity.core.config import Config
from ayintegrity.core.findings import Finding
from ayintegrity.core.requirements import RequirementSet, resolve_reference
from ayintegrity.core.rules import finding
from ayintegrity.extractors.base import split_ids

HEADER_LINES = 40  # the header field is searched in the first lines only

# File kinds whose header can carry references, by suffix (or exact name for Dockerfiles).
CODE_SUFFIXES = {
    ".py": "python",
    ".js": "js",
    ".mjs": "js",
    ".cjs": "js",
    ".html": "markup",
    ".css": "css",
    ".yaml": "hash",
    ".yml": "hash",
    ".toml": "hash",
    ".md": "markup",
    ".sh": "hash",
}
_SKIPPED_DIRS = {"__pycache__", "node_modules", ".git", ".venv", ".mypy_cache", ".ruff_cache"}


def file_kind(name: str, header_files: Sequence[str] = ()) -> str | None:
    """Comment syntax family of a file, None when it cannot carry a header; `header_files`
    are names without a suffix whose `#` header is read too (`Makefile`, `.gitignore`…).

    Requirements: AYI-FUN-210, AYI-FUN-280
    """
    if name == "Dockerfile" or name.startswith("Dockerfile.") or name in header_files:
        return "hash"
    return CODE_SUFFIXES.get(PurePosixPath(name).suffix)


_CONTINUATION = re.compile(r"^(?:#|//|\*|<!--)?\s*(?P<ids>[^|:]*?)\s*(?:\||-->|\*/|$)")


def header_references(text: str, header_field: str) -> tuple[list[str], int]:
    """Ids of the header field (`requirements: …`) and its line, ([], 0) when absent.

    Accepted: `# f:` (Python comments, YAML, TOML, shell, Dockerfile), `// f:`, ` * f:`
    (JS / CSS blocks), `<!-- … | f: … -->` (HTML / Markdown), and a bare `f:` line inside
    a module docstring or comment block. A list ending with a comma continues on the next
    lines of the same comment.

    Requirements: AYI-FUN-210
    """
    pattern = re.compile(
        rf"(?:^|[|#*/]|<!--)\s*{re.escape(header_field)}\s*(?P<ids>[^|]*?)\s*(?:\||-->|\*/|$)"
    )
    lines = text.splitlines()[:HEADER_LINES]
    for number, line in enumerate(lines, start=1):
        match = pattern.search(line.strip())
        if match:
            ids = match["ids"]
            for following in lines[number:]:
                if not ids.rstrip().endswith(","):
                    break
                more = _CONTINUATION.match(following.strip())
                if more is None or not more["ids"]:
                    break
                ids += " " + more["ids"]
            return split_ids(ids), number
    return [], 0


def check_ids(
    ids: list[str],
    path: str,
    line: int,
    reqset: RequirementSet,
    config: Config,
    *,
    criteria_expected: bool,
) -> list[Finding]:
    """Validate ids written in code (requirements) or tests (criteria): T001 / T002.

    Requirements: AYI-FUN-210, AYI-FUN-220
    """
    req_pattern = re.compile(rf"^{re.escape(config.prefix)}-[A-Z]+-\d{{3}}$")
    crit_pattern = re.compile(rf"^{re.escape(config.prefix)}-[A-Z]+-\d{{3}}\.\d+$")
    criteria = reqset.criteria
    findings: list[Finding] = []
    for ref in ids:
        if criteria_expected and req_pattern.match(ref):
            findings.append(
                finding("T001", path, line, f"{ref} is a requirement: name its criteria ({ref}.n)")
            )
        elif not criteria_expected and crit_pattern.match(ref):
            findings.append(
                finding("T001", path, line, f"{ref} is a criterion: reference the requirement")
            )
        elif not (crit_pattern if criteria_expected else req_pattern).match(ref):
            findings.append(finding("T001", path, line, f"invalid reference {ref!r}"))
        else:
            findings.extend(resolve_reference(ref, path, line, reqset, criteria))
    return findings


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Path glob (`**` any directories, `*` within a segment, `?` one character).

    Requirements: AYI-FUN-240
    """
    out = ""
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(rf"^{out}$")


def is_excluded(rel: str, patterns: list[str]) -> bool:
    """True when `rel` matches one of the exclusion globs.

    Requirements: AYI-FUN-240
    """
    return any(glob_to_regex(p).match(rel) for p in patterns)


def walk_files(config: Config, roots: list[str]) -> list[str]:
    """Relative POSIX paths of every file under the given roots (files or directories).

    Requirements: AYI-FUN-210, AYI-FUN-240
    """
    result: set[str] = set()
    for entry in roots:
        base = config.root / entry
        candidates = [base] if base.is_file() else sorted(base.rglob("*")) if base.is_dir() else []
        for path in candidates:
            rel_parts = path.relative_to(config.root).parts
            if not path.is_file() or any(
                p in _SKIPPED_DIRS or p.startswith(".") for p in rel_parts[:-1]
            ):
                continue
            result.add(PurePosixPath(*rel_parts).as_posix())
    return sorted(result)
