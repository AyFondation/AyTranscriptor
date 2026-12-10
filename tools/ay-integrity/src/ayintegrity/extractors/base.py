"""
version: 4
path: tools/ay-integrity/src/ayintegrity/extractors/base.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-210, AYI-FUN-220, AYI-FUN-240, AYI-TEC-120, AYI-TEC-140
Description: what extractors return — referencing code units, graph nodes and edges, collected
             tests — the extractor plugin interface, and the id-list syntax shared by every
             reference form. Lowest layer: imports nothing of the package.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol

_SEPARATOR = re.compile(r"[,\s]+")


def split_ids(text: str) -> list[str]:
    """Tokens of an id list separated by commas and/or spaces.

    Requirements: AYI-FUN-210
    """
    return [token for token in _SEPARATOR.split(text.strip()) if token]


@dataclass
class CodeUnit:
    """A referencing element: file, module, class, function, method (Python or JS).

    `public` units must carry their own (or their class's) references (T020); private ones
    inherit the file's.

    Requirements: AYI-FUN-210, AYI-FUN-240
    """

    qualname: str
    kind: str
    path: str
    line: int
    public: bool
    refs: list[str] = field(default_factory=list)
    inherited: list[str] = field(default_factory=list)
    body: tuple[int, int] | None = None  # first and last line of a function body
    node: str = ""  # id of its graph node, when the extractor gives one

    def owns_line(self, line: int) -> bool:
        """True when `line` is in the function body (lines run when the function is called).

        Requirements: AYI-FUN-620, AYI-FUN-630
        """
        return self.body is not None and self.body[0] <= line <= self.body[1]

    @property
    def label(self) -> str:
        """`path::qualname` (or the path alone for a file unit).

        Requirements: AYI-FUN-250
        """
        return self.path if self.kind == "file" else f"{self.path}::{self.qualname}"


@dataclass
class TestCase:
    """A collected test with the criteria it claims and its level markers.

    Requirements: AYI-FUN-220
    """

    __test__ = False  # not a pytest class

    nodeid: str
    path: str
    line: int
    levels: list[str] = field(default_factory=list)
    criteria: list[str] = field(default_factory=list)


def node_id(kind: str, qualname: str) -> str:
    """Stable node id: `<kind>:<qualified name>` (independent of unrelated code).

    Requirements: AYI-TEC-140
    """
    return f"{kind}:{qualname}"


@dataclass
class Node:
    """A graph node (kinds in docs/contracts-and-graph.md; plugins may add their own).

    Requirements: AYI-TEC-140, AYI-FUN-500
    """

    id: str
    kind: str
    name: str
    path: str = ""
    line: int = 0
    attrs: dict[str, Any] = field(default_factory=dict)


@dataclass
class Edge:
    """A directed graph edge `source --kind--> target`.

    Requirements: AYI-TEC-140, AYI-FUN-500
    """

    source: str
    target: str
    kind: str
    attrs: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExtractOptions:
    """Reference syntax and artifact locations configured by the project.

    Requirements: AYI-TEC-120
    """

    code_keyword: str = "Requirements:"
    js_tag: str = "@requirements"
    root: str = ""  # project root (absolute), for extractors reading generated artifacts
    openapi_file: str = ""  # committed OpenAPI document, relative to the root
    api_client: str = ""  # UI module holding every HTTP call, relative to the root


@dataclass
class Extraction:
    """What an extractor found in its files: referencing units (with their node ids),
    graph nodes and edges, and per-file errors `(path, line, message)`.

    Requirements: AYI-TEC-120
    """

    units: list[CodeUnit] = field(default_factory=list)
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    errors: list[tuple[str, int, str]] = field(default_factory=list)


class Extractor(Protocol):
    """Interface of extractor plugins (entry-point group `ayintegrity.extractors`).

    `extract` receives every file of its suffixes at once (relative path → text), so that
    references between files can be resolved; it never executes them (AYI-TEC-130).

    Requirements: AYI-TEC-120
    """

    name: str
    suffixes: tuple[str, ...]

    def extract(self, sources: Mapping[str, str], options: ExtractOptions) -> Extraction:
        """Units, nodes and edges of the given files.

        Requirements: AYI-TEC-120
        """
        ...
