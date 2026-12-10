"""
version: 2
path: tools/ay-integrity/tests/unit/test_graph.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-540, AYI-FUN-550, AYI-TEC-140
Description: graph built from the `basic` fixture (with a hand-made test run) — edges
             implements / verifies / covers, JSON schema, schema versions, workflow views,
             determinism, SVG rendering and its fallback.
"""

import json
import shutil
from pathlib import Path

import pytest

from ayintegrity.core.config import load_config
from ayintegrity.core.requirements import RequirementSet, load_requirements
from ayintegrity.core.testrun import TestResult, TestRun
from ayintegrity.graph.build import build_graph
from ayintegrity.graph.model import Graph, GraphError, graph_from_dict, load_graph, schema
from ayintegrity.graph.render import render_dot, render_mermaid, workflow, write_svg
from ayintegrity.trace.links import build_trace

ANSWER = "tests/test_demo.py::test_answer"
LAYERS = "tests/test_demo.py::TestLayers::test_layers"
E2E = "tests/test_end_to_end.py::test_demo_end_to_end"


def _graph(project: Path, run: TestRun | None = None) -> tuple[Graph, RequirementSet]:
    config = load_config(project)
    reqset = load_requirements(config)[0]
    return build_graph(build_trace(config, reqset, run), run), reqset


def _run(*tests: tuple[str, list[str], list[int]]) -> TestRun:
    results = [
        TestResult(nodeid, ["unit"], criteria, "passed", 0.0, {"src/demo.py": lines})
        for nodeid, criteria, lines in tests
    ]
    return TestRun([], results, {})


def _edges(graph: Graph, kind: str) -> set[tuple[str, str]]:
    return {(e.source, e.target) for e in graph.edges if e.kind == kind}


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-540.1")
def test_a_function_is_covered_when_one_of_its_body_lines_ran(project: Path) -> None:
    run = _run(
        (ANSWER, ["XX-FUN-110.1"], [15, 19]),
        (f"{LAYERS}[1]", ["XX-TEC-100.1"], [29]),
        (f"{LAYERS}[2]", ["XX-TEC-100.1"], [29]),
        (E2E, ["XX-FUN-100.1"], [10, 22]),  # import-time lines only: no body ran
    )
    graph, _ = _graph(project, run)
    assert _edges(graph, "covers") == {
        (f"test:{ANSWER}", "function:demo.run"),
        (f"test:{ANSWER}", "function:demo._helper"),
        (f"test:{LAYERS}", "function:demo.Layers.check"),  # parameter sets merged
    }


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-540.1")
def test_implements_and_verifies_edges(project: Path) -> None:
    graph, _ = _graph(project)
    implements = {
        (e.source, e.target, bool(e.attrs)) for e in graph.edges if e.kind == "implements"
    }
    assert ("function:demo.run", "requirement:XX-FUN-110", False) in implements
    assert ("function:demo._helper", "requirement:XX-FUN-100", True) in implements  # file refs
    assert ("function:demo.Layers.check", "requirement:XX-TEC-100", True) in implements  # class
    assert ("module:demo", "requirement:XX-FUN-100", False) in implements
    assert ("file:src/ui/index.html", "requirement:XX-FUN-100", False) in implements
    verifies = {(e.source, e.target): e.attrs for e in graph.edges if e.kind == "verifies"}
    assert verifies[(f"test:{ANSWER}", "requirement:XX-FUN-110")] == {
        "criteria": ["XX-FUN-110.1", "XX-FUN-110.2"]
    }
    assert not _edges(graph, "covers")  # no test run


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-550.1")
def test_graph_json_follows_the_shipped_schema(project: Path) -> None:
    jsonschema = pytest.importorskip("jsonschema")
    graph, _ = _graph(project, _run((ANSWER, ["XX-FUN-110.1"], [15])))
    data = json.loads(graph.to_json())
    jsonschema.validate(data, schema())
    data["nodes"][0]["unexpected"] = 1
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(data, schema())


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-140.2")
def test_schema_version_is_written_and_a_newer_major_is_refused(
    project: Path, tmp_path: Path
) -> None:
    graph, _ = _graph(project)
    path = tmp_path / "graph.json"
    path.write_text(graph.to_json(), encoding="utf-8")
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == "1.0"
    assert load_graph(path) == graph
    assert graph_from_dict({**graph.to_dict(), "schema_version": "1.7"}) == graph
    with pytest.raises(GraphError, match=r"graph schema 2\.0 is newer .* upgrade ay-integrity"):
        graph_from_dict({**graph.to_dict(), "schema_version": "2.0"})
    with pytest.raises(GraphError, match="without a valid schema_version"):
        graph_from_dict({"nodes": [], "edges": []})
    with pytest.raises(GraphError, match="malformed graph"):
        graph_from_dict({"schema_version": "1.0", "nodes": [{"id": "x"}], "edges": []})
    path.write_text("{", encoding="utf-8")
    with pytest.raises(GraphError):
        load_graph(path)


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-550.2")
def test_workflow_shows_implementing_nodes_paths_and_own_tests(project: Path) -> None:
    run = _run(
        (ANSWER, ["XX-FUN-110.1"], [15, 19]),
        (LAYERS, ["XX-TEC-100.1"], [19, 29]),  # runs _helper but verifies XX-TEC-100
        (E2E, ["XX-FUN-100.1"], []),
    )
    graph, reqset = _graph(project, run)
    view = workflow(graph, reqset, "XX-FUN-110")
    assert [n.id for n in view.nodes] == [
        "function:demo._helper",  # called by run (it implements XX-FUN-100 by its file)
        "function:demo.run",
        "function:src/ui/app.js::answer",
        "function:src/ui/app.js::helper",
    ]
    assert [(e.source, e.target) for e in view.calls] == [
        ("function:demo.run", "function:demo._helper"),
        ("function:src/ui/app.js::answer", "function:src/ui/app.js::helper"),
    ]
    assert [t.id for t in view.tests] == [f"test:{ANSWER}"]
    assert view.other_tests == 1
    text = render_mermaid(view, "Multi-line requirement")
    assert '    n1["run()"]' in text and "  n1 --> n0" in text
    assert '  t0(["test_answer"])' in text and "  t0 -. covers .-> n1" in text
    assert "Tests of other requirements also running this code: 1." in text
    unproven = render_mermaid(workflow(graph, reqset, "XX-FUN-100"), "Demo feature")
    assert "running none of this code: tests/test_end_to_end.py::test_demo_end_to_end." in unproven


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-550.2")
def test_workflow_of_a_requirement_without_code(project: Path) -> None:
    graph, reqset = _graph(project)
    text = render_mermaid(workflow(graph, reqset, "XX-FUN-120"), "Old behaviour")
    assert text.endswith("No code implements this requirement yet.\n")


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-550.3")
def test_output_is_deterministic(project: Path) -> None:
    first, _reqset = _graph(project)
    second, _ = _graph(project)
    assert first.to_json() == second.to_json()
    shuffled = Graph(list(reversed(first.nodes)), list(reversed(first.edges)) * 2)
    assert shuffled.to_json() == first.to_json()
    assert render_dot(first) == render_dot(second)


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-550.3")
def test_svg_is_rendered_or_skipped_with_a_notice(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    graph, _ = _graph(project)
    dot_text = render_dot(graph)
    assert 'subgraph cluster_0 { label="src/demo.py";' in dot_text
    if shutil.which("dot"):
        assert write_svg(dot_text, tmp_path / "out" / "system.svg") is None
        assert "<svg" in (tmp_path / "out" / "system.svg").read_text(encoding="utf-8")
        assert (
            write_svg(
                "not dot",
                tmp_path / "bad.svg",
            )
            is not None
        )
    monkeypatch.setattr("ayintegrity.graph.render.shutil.which", lambda _name: None)
    assert write_svg(dot_text, tmp_path / "skipped.svg") == (
        "SVG skipped: Graphviz `dot` not found on PATH"
    )
    assert not (tmp_path / "skipped.svg").exists()
