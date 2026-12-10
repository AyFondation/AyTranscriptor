"""
version: 1
path: tools/ay-integrity/tests/unit/test_python_graph.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-510, AYI-TEC-140
Description: Python graph extraction on inline sources — module names, signatures, call
             resolution (imports, relative, re-export, alias, self / base class, function-level
             import), externals, stable node ids.
"""

import pytest

from ayintegrity.extractors.base import ExtractOptions
from ayintegrity.extractors.python import PythonExtractor
from ayintegrity.extractors.python_graph import module_names

SOURCES = {
    "src/pkg/__init__.py": "from pkg.core import helper as exported\n",
    "src/pkg/util.py": (
        "def tool() -> int:\n    return 1\n\n\n"
        "def lazy() -> None:\n    pass\n\n\n"
        "class Base:\n    def inherited(self) -> None:\n        pass\n"
    ),
    "src/pkg/core.py": (
        "import json\n"
        "import pkg.util as u\n"
        "from pkg import exported\n"
        "from .util import Base, tool\n\n\n"
        "def helper() -> int:\n    return tool()\n\n\n"
        "alias = helper\n\n\n"
        "class Service(Base):\n"
        "    def run(self, n: int = 1, *, name: str | None = None) -> str:\n"
        "        self.step()\n"
        "        self.inherited()\n"
        "        items = []\n"
        "        items.append(1)\n"
        "        u.tool()\n"
        "        alias()\n"
        "        exported()\n"
        "        json.dumps(n)\n"
        "        return str(n)\n\n"
        "    def step(self) -> None:\n"
        "        from pkg.util import lazy\n\n"
        "        lazy()\n"
    ),
    "src/app.py": "async def main(argv: list[str]) -> int:\n    return 0\n",
}


def _extract(sources: dict[str, str]) -> tuple[dict[str, dict[str, object]], set[tuple[str, str]]]:
    result = PythonExtractor().extract(sources, ExtractOptions())
    nodes = {n.id: {"kind": n.kind, **n.attrs} for n in result.nodes}
    return nodes, {(e.source, e.target) for e in result.edges if e.kind == "calls"}


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-510.1")
def test_module_names_follow_packages() -> None:
    assert module_names(SOURCES) == {
        "src/app.py": "app",
        "src/pkg/__init__.py": "pkg",
        "src/pkg/core.py": "pkg.core",
        "src/pkg/util.py": "pkg.util",
    }


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-510.1")
def test_calls_are_resolved_within_the_project() -> None:
    _nodes, calls = _extract(SOURCES)
    run = "function:pkg.core.Service.run"
    assert {target for source, target in calls if source == run} == {
        "function:pkg.core.Service.step",  # self.method
        "function:pkg.util.Base.inherited",  # self.method from a base class
        "function:pkg.util.tool",  # module attribute through an aliased import
        "function:pkg.core.helper",  # module-level alias, and re-export through pkg
        "external:json.dumps",
        "external:str",
    }
    assert ("function:pkg.core.helper", "function:pkg.util.tool") in calls  # relative import
    assert ("function:pkg.core.Service.step", "function:pkg.util.lazy") in calls  # local import


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-510.1")
def test_unresolved_calls_are_kept_as_external_nodes() -> None:
    nodes, _calls = _extract(SOURCES)
    assert {i for i, n in nodes.items() if n["kind"] == "external"} == {
        "external:json.dumps",
        "external:str",
    }  # `items.append` (a local object) cannot be named statically


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-510.2")
def test_signatures_have_names_annotations_and_return() -> None:
    nodes, _calls = _extract(SOURCES)
    assert nodes["function:pkg.core.Service.run"]["signature"] == (
        "(self, n: int=1, *, name: str | None=None) -> str"
    )
    assert nodes["function:app.main"]["signature"] == "async (argv: list[str]) -> int"
    assert nodes["class:pkg.core.Service"] == {"kind": "class", "public": True}


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-140.1")
def test_node_ids_do_not_change_with_unrelated_code() -> None:
    before, _ = _extract(SOURCES)
    changed = dict(SOURCES)
    changed["src/pkg/core.py"] = "def added() -> None:\n    pass\n\n\n" + SOURCES["src/pkg/core.py"]
    after, _ = _extract(changed)
    assert set(after) - set(before) == {"function:pkg.core.added"}
    assert set(before) <= set(after)


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-510.1")
def test_units_carry_their_node_and_parse_errors_are_reported() -> None:
    sources = {
        "src/pkg/__init__.py": "",
        "src/pkg/util.py": SOURCES["src/pkg/util.py"],
        "src/bad.py": "def (:\n",
    }
    result = PythonExtractor().extract(sources, ExtractOptions())
    assert {u.qualname: u.node for u in result.units if u.path.endswith("util.py")} == {
        "<module>": "module:pkg.util",
        "tool": "function:pkg.util.tool",
        "lazy": "function:pkg.util.lazy",
        "Base": "class:pkg.util.Base",
        "Base.inherited": "function:pkg.util.Base.inherited",
    }
    assert [(path, line) for path, line, _msg in result.errors] == [("src/bad.py", 1)]


EDGE_CASES = {
    "src/pkg/__init__.py": "",
    "src/pkg/util.py": "def tool() -> int:\n    return 1\n",
    "src/pkg/sub/__init__.py": "from .loop import ping as pong\n",
    "src/pkg/sub/loop.py": "from . import pong as ping\n",  # re-export cycle
    "src/pkg/sub/helpers.py": "def aid() -> None:\n    pass\n",
    "src/pkg/sub/edge.py": (
        "from typing import TYPE_CHECKING\n"
        "try:\n    import json as fast\nexcept ImportError:\n    fast = None\n"
        "if TYPE_CHECKING:\n    from os.path import *\n"
        "from ..util import tool\n"
        "import pkg.sub.helpers\n\n\n"
        "class Outer:\n"
        "    class Inner:\n"
        "        def go(self) -> None:\n"
        "            self.missing()\n"
        "            self.child.go()\n\n\n"
        "def calls() -> None:\n"
        "    def inner() -> None:\n        pass\n\n"
        "    inner()\n"
        "    make()()\n"
        "    fast.dumps(1)\n"
        "    tool()\n"
        "    pkg.sub.helpers.aid()\n"
        "    from .loop import ping\n\n"
        "    ping()\n"
    ),
}


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-510.1")
def test_resolution_edge_cases() -> None:
    nodes, calls = _extract(EDGE_CASES)
    targets = {target for source, target in calls if source == "function:pkg.sub.edge.calls"}
    cycle = {t for t in targets if t.startswith("external:pkg.sub.")}
    assert targets - cycle == {
        "function:pkg.util.tool",  # `from ..` (two levels up)
        "function:pkg.sub.helpers.aid",  # full dotted path after `import pkg.sub.helpers`
        "external:json.dumps",  # import inside try
        "external:make",  # `make()()`: the outer call has no name
    }  # `inner()` is a local function: not a project node, skipped
    assert len(cycle) == 1  # the re-export cycle ends, kept as external
    assert "function:pkg.sub.edge.Outer.Inner.go" in nodes
    assert not {t for s, t in calls if s == "function:pkg.sub.edge.Outer.Inner.go"}
