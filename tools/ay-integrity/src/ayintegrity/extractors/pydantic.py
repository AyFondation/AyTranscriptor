"""
version: 1
path: tools/ay-integrity/src/ayintegrity/extractors/pydantic.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-520, AYI-TEC-120, AYI-TEC-130
Description: the `pydantic` extractor, static (sources parsed, never imported): models are the
             classes whose bases reach `pydantic.BaseModel`; their annotated fields are
             attribute nodes. In functions, `p.field` on a parameter annotated with a model
             gives `reads` (load) or `writes` (store); a return annotation naming a model gives
             `returns`.
"""

import ast
from collections.abc import Mapping

from ayintegrity.extractors import python_graph
from ayintegrity.extractors.base import Edge, Extraction, ExtractOptions, Node, node_id

BASE_MODELS = ("pydantic.BaseModel", "pydantic.main.BaseModel")
_FunctionDef = ast.FunctionDef | ast.AsyncFunctionDef


class PydanticExtractor:
    """Models, attributes and the functions reading, writing or returning them.

    Requirements: AYI-FUN-520, AYI-TEC-120
    """

    name = "pydantic"
    suffixes: tuple[str, ...] = (".py",)

    def extract(self, sources: Mapping[str, str], options: ExtractOptions) -> Extraction:
        """Parse the files (parse errors are reported by the `python` extractor).

        Requirements: AYI-FUN-520, AYI-TEC-130
        """
        trees: dict[str, ast.Module] = {}
        for rel, text in sorted(sources.items()):
            try:
                trees[rel] = ast.parse(text, filename=rel)
            except SyntaxError:
                continue
        index = python_graph.index(trees, python_graph.module_names(sources))
        result = Extraction()
        fields = _models(index, result)
        for module in index.modules.values():
            _accesses(index, module.name, module.tree, fields, result)
        return result


def _is_model(index: python_graph.Index, cls: str) -> bool:
    return any(base in BASE_MODELS for base in index.ancestors(cls))


def _models(index: python_graph.Index, result: Extraction) -> dict[str, dict[str, str]]:
    """Model → {field: attribute node id}, inherited fields included."""
    own: dict[str, dict[str, str]] = {}
    for module in index.modules.values():
        for node in ast.walk(module.tree):
            if not isinstance(node, ast.ClassDef):
                continue
            dotted = _class_dotted(index, module.name, node)
            if dotted is None or not _is_model(index, dotted):
                continue
            qualname = dotted[len(module.name) + 1 :]
            result.nodes.append(
                Node(node_id("model", dotted), "model", qualname, module.path, node.lineno)
            )
            own[dotted] = {}
            for item in node.body:
                if (
                    isinstance(item, ast.AnnAssign)
                    and isinstance(item.target, ast.Name)
                    and not item.target.id.startswith("_")
                    and "ClassVar" not in ast.unparse(item.annotation)
                ):
                    attr = node_id("attribute", f"{dotted}.{item.target.id}")
                    own[dotted][item.target.id] = attr
                    result.nodes.append(
                        Node(
                            attr,
                            "attribute",
                            f"{qualname}.{item.target.id}",
                            module.path,
                            item.lineno,
                            {"annotation": ast.unparse(item.annotation)},
                        )
                    )
    merged: dict[str, dict[str, str]] = {}
    for model in own:
        merged[model] = {}
        for base in reversed(index.ancestors(model)):
            merged[model].update(own.get(base, {}))
    return merged


def _class_dotted(index: python_graph.Index, module: str, target: ast.ClassDef) -> str | None:
    def search(body: list[ast.stmt], prefix: str) -> str | None:
        for node in body:
            if node is target:
                return f"{module}.{prefix}{node.name}"
            if isinstance(node, ast.ClassDef):
                found = search(node.body, f"{prefix}{node.name}.")
                if found:
                    return found
        return None

    return search(index.modules[module].tree.body, "")


def model_of(
    index: python_graph.Index,
    module: str,
    annotation: ast.expr | None,
    models: Mapping[str, object],
) -> list[str]:
    """Models named by an annotation: `M`, `M | None`, `Optional[M]`, `list[M]`, quoted `"M"`.

    Requirements: AYI-FUN-520
    """
    if annotation is None:
        return []
    if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
        try:
            annotation = ast.parse(annotation.value, mode="eval").body
        except SyntaxError:
            return []
    found: list[str] = []
    for node in ast.walk(annotation):
        if isinstance(node, ast.Name | ast.Attribute):
            dotted = index.resolve(module, node)
            if dotted is not None and dotted in models:
                found.append(dotted)
    return sorted(set(found))


def _accesses(
    index: python_graph.Index,
    module: str,
    tree: ast.Module,
    fields: dict[str, dict[str, str]],
    result: Extraction,
) -> None:
    def visit(body: list[ast.stmt], prefix: str) -> None:
        for node in body:
            if isinstance(node, ast.ClassDef):
                visit(node.body, f"{prefix}{node.name}.")
            elif isinstance(node, _FunctionDef):
                _function(
                    index,
                    module,
                    node,
                    node_id("function", f"{module}.{prefix}{node.name}"),
                    fields,
                    result,
                )

    visit(tree.body, "")


def _function(
    index: python_graph.Index,
    module: str,
    func: _FunctionDef,
    source: str,
    fields: dict[str, dict[str, str]],
    result: Extraction,
) -> None:
    args = func.args
    typed: dict[str, list[str]] = {}
    for arg in [*args.posonlyargs, *args.args, *args.kwonlyargs]:
        found = model_of(index, module, arg.annotation, fields)
        if found:
            typed[arg.arg] = found
    edges = set()
    for model in model_of(index, module, func.returns, fields):
        edges.add((node_id("model", model), "returns"))
    for node in ast.walk(func):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            for model in typed.get(node.value.id, []):
                attr = fields[model].get(node.attr)
                if attr:
                    kind = "writes" if isinstance(node.ctx, ast.Store | ast.Del) else "reads"
                    edges.add((attr, kind))
    result.edges += [Edge(source, target, kind) for target, kind in sorted(edges)]
