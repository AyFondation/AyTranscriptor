"""
version: 2
path: tools/ay-integrity/src/ayintegrity/commands/graph.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-500, AYI-FUN-530, AYI-FUN-550, AYI-TEC-410
Description: `ayintegrity graph` — builds the graph (with `covers` edges when a test run is
             recorded) and writes the configured formats to `graph.output_dir`: `graph.json`,
             one Mermaid page per top-level functional requirement, `system.svg`. Files are
             rewritten only when their content changes. `--req X` prints the view of X.
             JavaScript files to draw need the `js` extra (handlers, calls, requests).
"""

from dataclasses import dataclass, field

from ayintegrity.core.config import Config
from ayintegrity.core.extras import require
from ayintegrity.core.references import walk_files
from ayintegrity.core.requirements import load_requirements
from ayintegrity.core.testrun import read_testrun
from ayintegrity.graph.build import build_graph
from ayintegrity.graph.render import render_dot, render_mermaid, workflow, write_svg
from ayintegrity.trace.links import build_trace, extraction_plan


class UnknownRequirement(Exception):
    """`--req` names no requirement.

    Requirements: AYI-FUN-550
    """


@dataclass
class GraphResult:
    """Files written or unchanged, notices, and the printed view.

    Requirements: AYI-FUN-550
    """

    written: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)
    view: str | None = None


def run_graph(config: Config, *, req: str | None = None) -> GraphResult:
    """Build the graph and write its views, or return the view of one requirement.

    Requirements: AYI-FUN-500, AYI-FUN-530, AYI-FUN-550, AYI-TEC-410
    """
    if "js-esm" in extraction_plan(config, walk_files(config, list(config.trace["code_paths"]))):
        require("tree_sitter_javascript", "js", "the JavaScript graph (AYI-FUN-530)")
    reqset, _format_findings = load_requirements(config)
    run = read_testrun(config)
    graph = build_graph(build_trace(config, reqset, run), run)
    result = GraphResult()
    if req is not None:
        if req not in reqset.requirements:
            raise UnknownRequirement(f"unknown requirement {req}")
        result.view = render_mermaid(workflow(graph, reqset, req), reqset.requirements[req].title)
        return result
    out = str(config.graph["output_dir"]).rstrip("/")
    formats = config.graph["formats"]
    files: dict[str, str] = {}
    if "json" in formats:
        files[f"{out}/graph.json"] = graph.to_json()
    if "mermaid" in formats:
        for rid, requirement in sorted(reqset.requirements.items()):
            if rid.split("-")[1:2] == ["FUN"] and not requirement.parent:
                view = workflow(graph, reqset, rid)
                files[f"{out}/{rid}.md"] = render_mermaid(view, requirement.title)
    for rel, text in files.items():
        path = config.root / rel
        if path.is_file() and path.read_text(encoding="utf-8") == text:
            result.unchanged.append(rel)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        result.written.append(rel)
    if "svg" in formats:
        notice = write_svg(render_dot(graph), config.root / out / "system.svg")
        if notice:
            result.notices.append(notice)
        else:
            result.written.append(f"{out}/system.svg")
    return result
