"""
version: 1
path: tools/ay-integrity/src/ayintegrity/core/jscoverage.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-330
Description: V8 precise (block) coverage of browser scripts mapped to source lines of the UI
             files. A script is attributed to a file of the UI component paths by its URL —
             `file://` URL: the file itself; `http(s)://` URL: the file whose project path ends
             with the URL path (static files served from a directory; a URL matching
             several files is not attributed) — other scripts are ignored. Code lines are the
             lines holding code once comments and literal contents are masked; a code line is
             covered when one of its code characters ran.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from ayintegrity.extractors.js_esm import mask

JS_SUFFIXES = (".js", ".mjs")


@dataclass
class ScriptLines:
    """Code lines of one UI file and those a run executed.

    Requirements: AYI-FUN-330
    """

    code: set[int] = field(default_factory=set)
    covered: set[int] = field(default_factory=set)


def script_file(url: str, root: Path, ui_files: set[str]) -> str | None:
    """Project path of the UI file a script URL was loaded from, else None.

    Requirements: AYI-FUN-330
    """
    parts = urlsplit(url)
    if parts.scheme == "file":
        try:
            rel = Path(unquote(parts.path)).resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return None
        return rel if rel in ui_files else None
    if parts.scheme not in ("http", "https"):
        return None
    path = unquote(parts.path)
    if not path.endswith(JS_SUFFIXES):
        return None
    matches = [rel for rel in ui_files if f"/{rel}".endswith(path)]
    return matches[0] if len(matches) == 1 else None  # ambiguous: not attributed


def _utf16_offsets(text: str) -> list[int]:
    """Index in `text` of each UTF-16 code unit offset (V8 offsets count UTF-16 units)."""
    index: list[int] = []
    for position, char in enumerate(text):
        index.extend([position] * (2 if ord(char) > 0xFFFF else 1))
    index.append(len(text))
    return index


def script_lines(text: str, functions: list[dict[str, Any]]) -> ScriptLines:
    """Code and executed lines of one script from its V8 `functions` (block coverage).

    Ranges are applied from the outermost to the innermost, so a block's count overrides
    the count of the function or block around it.

    Requirements: AYI-FUN-330
    """
    to_index = _utf16_offsets(text)
    counts = [0] * len(text)
    ranges = [
        (r["startOffset"], r["endOffset"], r["count"]) for f in functions for r in f["ranges"]
    ]
    for start, end, count in sorted(ranges, key=lambda r: (r[0], -r[1])):
        first = to_index[min(start, len(to_index) - 1)]
        last = to_index[min(end, len(to_index) - 1)]
        counts[first:last] = [count] * (last - first)
    masked = mask(text)
    result = ScriptLines()
    line = 1
    for position, char in enumerate(masked):
        if char == "\n":
            line += 1
        elif not char.isspace():
            result.code.add(line)
            if counts[position] > 0:
                result.covered.add(line)
    return result


def code_lines(text: str) -> set[int]:
    """Code lines of a UI file no test loaded (all of them uncovered).

    Requirements: AYI-FUN-330
    """
    return script_lines(text, []).code
