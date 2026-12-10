"""
version: 3
path: tools/ay-integrity/src/ayintegrity/extractors/python.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-210, AYI-FUN-220, AYI-FUN-240, AYI-FUN-510, AYI-FUN-620, AYI-TEC-120,
              AYI-TEC-130
Description: Python sources read with `ast` (never imported): docstring references of modules,
             classes, functions and methods; pytest markers of test functions (static view of
             the collection, replaced by the pytest plugin's in increment 0c); the `python`
             extractor plugin (units + graph of python_graph).
"""

import ast
from collections.abc import Mapping
from dataclasses import dataclass, field

from ayintegrity.extractors import python_graph
from ayintegrity.extractors.base import (
    CodeUnit,
    Extraction,
    ExtractOptions,
    TestCase,
    node_id,
    split_ids,
)

LEVELS = ("unit", "integration", "functional")
_Def = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


class ParseError(Exception):
    """The file is not valid Python.

    Requirements: AYI-FUN-210
    """


def parse(text: str, rel: str) -> ast.Module:
    """Parse source text without executing it.

    Requirements: AYI-FUN-210, AYI-TEC-130
    """
    try:
        return ast.parse(text, filename=rel)
    except SyntaxError as exc:
        raise ParseError(f"{rel}:{exc.lineno}: {exc.msg}") from exc


def docstring_references(node: ast.Module | _Def, keyword: str) -> list[str]:
    """Ids on the docstring line(s) starting with the keyword (`Requirements:`).

    Requirements: AYI-FUN-210
    """
    doc = ast.get_docstring(node, clean=True) or ""
    ids: list[str] = []
    for line in doc.splitlines():
        stripped = line.strip()
        if stripped.startswith(keyword):
            ids.extend(split_ids(stripped[len(keyword) :]))
    return ids


def code_units(tree: ast.Module, rel: str, keyword: str) -> list[CodeUnit]:
    """Module, classes, functions and methods with their own references.

    Public: name without leading underscore (dunders included as private), every enclosing
    class public. Nested functions are implementation details and not listed. Methods
    inherit the references of their class.

    Requirements: AYI-FUN-210, AYI-FUN-240
    """
    module_refs = docstring_references(tree, keyword)
    units = [CodeUnit("<module>", "module", rel, 1, False, module_refs)]

    def visit(body: list[ast.stmt], prefix: str, public: bool, inherited: list[str]) -> None:
        for node in body:
            if not isinstance(node, _Def):
                continue
            is_class = isinstance(node, ast.ClassDef)
            qualname = f"{prefix}{node.name}"
            unit_public = public and not node.name.startswith("_")
            kind = "class" if is_class else ("method" if prefix else "function")
            refs = docstring_references(node, keyword)
            line = node.decorator_list[0].lineno if node.decorator_list else node.lineno
            span = (
                None
                if isinstance(node, ast.ClassDef)
                else (_body_start(node), node.end_lineno or node.lineno)
            )
            units.append(
                CodeUnit(qualname, kind, rel, line, unit_public, refs, list(inherited), span)
            )
            if is_class:
                visit(node.body, f"{qualname}.", unit_public, refs or inherited)

    visit(tree.body, "", True, [])
    return units


def _body_start(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    """First line run on call: after the signature and the docstring."""
    body = node.body
    has_doc = (
        len(body) > 1
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    )
    return body[1].lineno if has_doc else body[0].lineno


@dataclass
class _Marks:
    levels: list[str] = field(default_factory=list)
    criteria: list[str] = field(default_factory=list)
    unreadable: list[int] = field(default_factory=list)


def _mark_name(node: ast.expr) -> tuple[str, ast.Call | None] | None:
    """`pytest.mark.x`, `mark.x` or calls of them → ("x", call)."""
    call = node if isinstance(node, ast.Call) else None
    target = call.func if call else node
    if not isinstance(target, ast.Attribute):
        return None
    owner = target.value
    if isinstance(owner, ast.Attribute) and owner.attr == "mark":
        return target.attr, call
    if isinstance(owner, ast.Name) and owner.id == "mark":
        return target.attr, call
    return None


def _collect(nodes: list[ast.expr], marker: str, marks: _Marks) -> None:
    for node in nodes:
        found = _mark_name(node)
        if found is None:
            continue
        name, call = found
        if name in LEVELS:
            marks.levels.append(name)
        elif name == marker:
            for arg in call.args if call else []:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    marks.criteria.extend(split_ids(arg.value))
                else:
                    marks.unreadable.append(arg.lineno)


def _pytestmark(body: list[ast.stmt]) -> list[ast.expr]:
    for node in body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets
        ):
            value = node.value
            return list(value.elts) if isinstance(value, ast.List | ast.Tuple) else [value]
    return []


def collect_tests(tree: ast.Module, rel: str, marker: str) -> tuple[list[TestCase], list[int]]:
    """Tests (`test*` functions, also in `Test*` classes) with merged module, class and
    function markers; plus lines of marker arguments that are not string literals.

    Requirements: AYI-FUN-220
    """
    cases: list[TestCase] = []
    unreadable: list[int] = []

    def add(node: ast.FunctionDef | ast.AsyncFunctionDef, nodeid: str, outer: _Marks) -> None:
        marks = _Marks(list(outer.levels), list(outer.criteria))
        _collect(node.decorator_list, marker, marks)
        unreadable.extend(marks.unreadable)
        line = node.decorator_list[0].lineno if node.decorator_list else node.lineno
        cases.append(TestCase(nodeid, rel, line, sorted(set(marks.levels)), marks.criteria))

    module = _Marks()
    _collect(_pytestmark(tree.body), marker, module)
    unreadable.extend(module.unreadable)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith(
            "test"
        ):
            add(node, f"{rel}::{node.name}", module)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            klass = _Marks(list(module.levels), list(module.criteria))
            _collect([*node.decorator_list, *_pytestmark(node.body)], marker, klass)
            unreadable.extend(klass.unreadable)
            for item in node.body:
                if isinstance(
                    item, ast.FunctionDef | ast.AsyncFunctionDef
                ) and item.name.startswith("test"):
                    add(item, f"{rel}::{node.name}::{item.name}", klass)
    return cases, sorted(set(unreadable))


class PythonExtractor:
    """The `python` extractor: references, module / class / function nodes, `calls` edges.

    Requirements: AYI-TEC-120, AYI-FUN-510
    """

    name = "python"
    suffixes: tuple[str, ...] = (".py",)

    def extract(self, sources: Mapping[str, str], options: ExtractOptions) -> Extraction:
        """Parse every file (never import it) and link units to their nodes.

        Requirements: AYI-TEC-120, AYI-FUN-510, AYI-TEC-130
        """
        result = Extraction()
        trees: dict[str, ast.Module] = {}
        for rel, text in sorted(sources.items()):
            try:
                trees[rel] = parse(text, rel)
            except ParseError as exc:
                result.errors.append((rel, 1, f"cannot parse: {exc}"))
        names = python_graph.module_names(sources)
        for rel, tree in trees.items():
            for unit in code_units(tree, rel, options.code_keyword):
                if unit.kind == "module":
                    unit.node = node_id("module", names[rel])
                else:
                    kind = "class" if unit.kind == "class" else "function"
                    unit.node = node_id(kind, f"{names[rel]}.{unit.qualname}")
                result.units.append(unit)
        result.nodes, result.edges = python_graph.build(trees, names)
        return result
