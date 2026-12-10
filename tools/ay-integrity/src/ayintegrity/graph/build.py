"""
version: 1
path: tools/ay-integrity/src/ayintegrity/graph/build.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-500, AYI-FUN-540
Description: the project graph from one trace — extractor nodes and edges, requirement and
             test nodes, `implements` (own references; inherited file or class references
             flagged `inherited`), `verifies` (test → requirement, with the criteria) and,
             when a test run is recorded, `covers` (test → function whose body ran).
"""

from collections import defaultdict

from ayintegrity.core.testrun import TestRun
from ayintegrity.extractors.base import CodeUnit, Edge, Node, node_id
from ayintegrity.graph.model import Graph
from ayintegrity.trace.links import Trace


def build_graph(trace: Trace, run: TestRun | None = None) -> Graph:
    """Every node and edge of the project.

    Requirements: AYI-FUN-500, AYI-FUN-540
    """
    nodes: list[Node] = list(trace.nodes)
    edges: list[Edge] = list(trace.edges)
    reqset = trace.reqset
    for rid, req in sorted(reqset.requirements.items()):
        attrs = {
            "title": req.title,
            "status": req.status,
            "priority": req.priority,
            "parent": req.parent or "",
        }
        nodes.append(
            Node(node_id("requirement", rid), "requirement", rid, req.path, req.line, attrs)
        )
    file_nodes, implements = _implements(trace)
    nodes += file_nodes
    edges += implements
    test_nodes, verifies = _tests(trace)
    nodes += test_nodes
    edges += verifies
    if run is not None:
        known = {n.id for n in nodes}
        for result in run.tests:
            test = node_id("test", result.base)
            if test not in known:
                known.add(test)
                nodes.append(
                    Node(
                        test,
                        "test",
                        result.base,
                        result.base.split("::")[0],
                        0,
                        {"levels": result.levels},
                    )
                )
        edges += covers(trace.units, run)
    return Graph(nodes, edges)


def _implements(trace: Trace) -> tuple[list[Node], list[Edge]]:
    requirements = trace.reqset.requirements
    file_refs = {u.path: u.refs for u in trace.units if u.kind == "file"}
    nodes: list[Node] = []
    edges: list[Edge] = []
    for unit in trace.units:
        source = unit.node
        own, inherited = list(unit.refs), []
        if unit.kind == "file":
            if not source and unit.refs:
                source = node_id("file", unit.path)
                nodes.append(Node(source, "file", unit.path, unit.path, unit.line))
        elif not own:
            inherited = unit.inherited or ([] if unit.public else file_refs.get(unit.path, []))
        if not source:
            continue
        edges += [
            Edge(source, node_id("requirement", r), "implements") for r in own if r in requirements
        ]
        edges += [
            Edge(source, node_id("requirement", r), "implements", {"inherited": True})
            for r in inherited
            if r in requirements
        ]
    return nodes, edges


def _tests(trace: Trace) -> tuple[list[Node], list[Edge]]:
    criteria = trace.reqset.criteria
    nodes: list[Node] = []
    edges: list[Edge] = []
    for case in trace.tests:
        test = node_id("test", case.nodeid)
        nodes.append(Node(test, "test", case.nodeid, case.path, case.line, {"levels": case.levels}))
        by_requirement: dict[str, set[str]] = defaultdict(set)
        for crit in case.criteria:
            if crit in criteria:
                by_requirement[criteria[crit].requirement_id].add(crit)
        edges += [
            Edge(test, node_id("requirement", rid), "verifies", {"criteria": sorted(crits)})
            for rid, crits in sorted(by_requirement.items())
        ]
    return nodes, edges


def covers(units: list[CodeUnit], run: TestRun) -> list[Edge]:
    """`covers` edges: a function is covered by a test when at least one line of its body
    ran in that test (parameter sets merged into one test node).

    Requirements: AYI-FUN-540
    """
    by_file: dict[str, list[CodeUnit]] = defaultdict(list)
    for unit in units:
        if unit.body is not None and unit.node:
            by_file[unit.path].append(unit)
    edges = []
    for result in run.tests:
        test = node_id("test", result.base)
        for path, lines in result.lines.items():
            for unit in by_file.get(path, []):
                if any(unit.owns_line(line) for line in lines):
                    edges.append(Edge(test, unit.node, "covers"))
    return edges
