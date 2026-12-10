"""
version: 1
path: tools/ay-integrity/src/ayintegrity/graph/model.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-140, AYI-FUN-550
Description: the graph and its JSON form (`graph.json`): schema version, deterministic order
             (nodes by id, edges by source, kind, target), loading with a clear failure on a
             newer major schema version. The JSON schema ships next to this module.
"""

import json
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

from ayintegrity.extractors.base import Edge, Node

SCHEMA_VERSION = "1.0"
GENERATED = "ayintegrity graph — do not edit by hand"


class GraphError(Exception):
    """Unreadable or incompatible graph file.

    Requirements: AYI-TEC-140
    """


@dataclass
class Graph:
    """Nodes and edges, sorted and without duplicates.

    Requirements: AYI-TEC-140, AYI-FUN-500
    """

    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.nodes = sorted({n.id: n for n in self.nodes}.values(), key=lambda n: n.id)
        unique = {(e.source, e.kind, e.target): e for e in self.edges}
        self.edges = [unique[key] for key in sorted(unique)]

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready form, following the shipped schema.

        Requirements: AYI-FUN-550
        """
        return {
            "schema_version": SCHEMA_VERSION,
            "generated_by": GENERATED,
            "nodes": [
                {
                    "id": n.id,
                    "kind": n.kind,
                    "name": n.name,
                    "path": n.path,
                    "line": n.line,
                    "attrs": n.attrs,
                }
                for n in self.nodes
            ],
            "edges": [
                {"source": e.source, "kind": e.kind, "target": e.target, "attrs": e.attrs}
                for e in self.edges
            ],
        }

    def to_json(self) -> str:
        """Deterministic JSON text.

        Requirements: AYI-FUN-550
        """
        return json.dumps(self.to_dict(), indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def schema() -> dict[str, Any]:
    """The JSON schema of `graph.json` shipped with the tool.

    Requirements: AYI-FUN-550
    """
    text = resources.files("ayintegrity.graph").joinpath("schema.json").read_text("utf-8")
    data: dict[str, Any] = json.loads(text)
    return data


def graph_from_dict(data: dict[str, Any]) -> Graph:
    """Rebuild a graph; a newer major schema version is refused.

    Requirements: AYI-TEC-140
    """
    version = str(data.get("schema_version", ""))
    major = version.split(".")[0]
    if not major.isdigit():
        raise GraphError(f"graph without a valid schema_version ({version!r})")
    if int(major) > int(SCHEMA_VERSION.split(".")[0]):
        raise GraphError(
            f"graph schema {version} is newer than this tool supports ({SCHEMA_VERSION}): "
            "upgrade ay-integrity"
        )
    try:
        nodes = [
            Node(
                n["id"],
                n["kind"],
                n["name"],
                n.get("path", ""),
                n.get("line", 0),
                n.get("attrs", {}),
            )
            for n in data["nodes"]
        ]
        edges = [
            Edge(e["source"], e["target"], e["kind"], e.get("attrs", {})) for e in data["edges"]
        ]
    except (KeyError, TypeError) as exc:
        raise GraphError(f"malformed graph: {exc}") from exc
    return Graph(nodes, edges)


def load_graph(path: Path) -> Graph:
    """Read a `graph.json` file.

    Requirements: AYI-TEC-140
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GraphError(f"{path}: {exc}") from exc
    return graph_from_dict(data)
