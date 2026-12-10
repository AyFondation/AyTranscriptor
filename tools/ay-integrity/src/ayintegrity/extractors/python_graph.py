"""
version: 2
path: tools/ay-integrity/src/ayintegrity/extractors/python_graph.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-510, AYI-FUN-520, AYI-TEC-130, AYI-TEC-140
Description: Python graph from parsed sources (never imported) — module, class and function
             nodes with typed signatures, and `calls` edges resolved statically within the
             project: imports (absolute, relative, aliased, inside functions), re-exports,
             `self.method` / `cls.method` (base classes included), module attributes and
             module-level aliases. Other calls by name become `external` nodes; calls on
             local objects (`items.append`) cannot be named statically and are skipped.
             The project index (modules, scopes, definitions, resolved bases) is shared with
             the `pydantic` extractor.
"""

import ast
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

from ayintegrity.extractors.base import Edge, Node, node_id

_FunctionDef = ast.FunctionDef | ast.AsyncFunctionDef
_MAX_HOPS = 8  # re-export and base-class chains followed at most this deep


def module_names(paths: Iterable[str]) -> dict[str, str]:
    """Dotted module name of each `.py` path: packages are directories with `__init__.py`
    among the given paths; the first directory without one is the import root.

    Requirements: AYI-FUN-510
    """
    paths = sorted(paths)
    packages = {p.rsplit("/", 1)[0] for p in paths if p.endswith("/__init__.py")}
    names: dict[str, str] = {}
    for path in paths:
        parts = path[: -len(".py")].split("/")
        start = len(parts) - 1
        while start > 0 and "/".join(parts[:start]) in packages:
            start -= 1
        dotted = parts[start:]
        if dotted[-1] == "__init__" and len(dotted) > 1:
            dotted = dotted[:-1]
        names[path] = ".".join(dotted)
    return names


def signature(node: _FunctionDef) -> str:
    """`(params with annotations and defaults) -> return annotation`.

    Requirements: AYI-FUN-510
    """
    prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
    returns = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    return f"{prefix}({ast.unparse(node.args)}){returns}"


@dataclass
class _Module:
    name: str
    path: str
    tree: ast.Module
    is_package: bool
    scope: dict[str, str] = field(default_factory=dict)  # local name → dotted target


@dataclass
class Index:
    """Static view of a set of modules: their scopes, definitions and class bases.

    Requirements: AYI-FUN-510, AYI-FUN-520
    """

    modules: dict[str, _Module] = field(default_factory=dict)  # dotted name → module
    known: dict[str, str] = field(default_factory=dict)  # dotted name → node id
    bases: dict[str, list[str]] = field(default_factory=dict)  # class → resolved bases
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    external: set[str] = field(default_factory=set)

    def resolve(
        self, module: str, expr: ast.expr, scope: dict[str, str] | None = None
    ) -> str | None:
        """Dotted target of a name or attribute chain written in `module`.

        Requirements: AYI-FUN-520
        """
        parts = _dotted(expr)
        names = scope if scope is not None else self.modules[module].scope
        if parts is None or parts[0] not in names:
            return None
        return _resolve(self, ".".join([names[parts[0]], *parts[1:]]))

    def ancestors(self, cls: str) -> list[str]:
        """The class and its base classes (resolved, project or not), nearest first.

        Requirements: AYI-FUN-520
        """
        order: list[str] = []
        pending = [cls]
        while pending and len(order) < _MAX_HOPS:
            current = pending.pop(0)
            if current not in order:
                order.append(current)
                pending += self.bases.get(current, [])
        return order


def index(trees: dict[str, ast.Module], names: dict[str, str]) -> Index:
    """Definitions, scopes and resolved class bases of parsed modules (path → tree).

    Requirements: AYI-FUN-510, AYI-FUN-520
    """
    project = Index()
    for path, tree in sorted(trees.items()):
        module = _Module(names[path], path, tree, path.endswith("__init__.py"))
        project.modules[module.name] = module
        _define(project, module)
    for module in project.modules.values():
        module.scope.update(_imports(_module_level(module.tree.body), module))
        _aliases(project, module)
    for module in project.modules.values():
        _class_bases(project, module)
    return project


def build(trees: dict[str, ast.Module], names: dict[str, str]) -> tuple[list[Node], list[Edge]]:
    """Nodes and `calls` edges of a set of parsed modules (path → tree).

    Requirements: AYI-FUN-510
    """
    project = index(trees, names)
    for module in project.modules.values():
        _calls(project, module)
    project.nodes += [Node(node_id("external", e), "external", e) for e in project.external]
    return project.nodes, project.edges


def _define(project: Index, module: _Module) -> None:
    mod_id = node_id("module", module.name)
    project.nodes.append(Node(mod_id, "module", module.name, module.path, 1))
    project.known[module.name] = mod_id

    def visit(body: list[ast.stmt], prefix: str, public: bool) -> None:
        for node in body:
            if isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
                qualname = f"{prefix}{node.name}"
                dotted = f"{module.name}.{qualname}"
                is_public = public and not node.name.startswith("_")
                line = node.decorator_list[0].lineno if node.decorator_list else node.lineno
                attrs: dict[str, Any] = {"public": is_public}
                if isinstance(node, ast.ClassDef):
                    kind = "class"
                else:
                    kind, attrs["signature"] = "function", signature(node)
                project.nodes.append(
                    Node(node_id(kind, dotted), kind, qualname, module.path, line, attrs)
                )
                project.known[dotted] = node_id(kind, dotted)
                if isinstance(node, ast.ClassDef):
                    visit(node.body, f"{qualname}.", is_public)
                if prefix == "":
                    module.scope.setdefault(node.name, dotted)

    visit(module.tree.body, "", True)


def _module_level(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """Statements run at import, descending into if / try / with blocks."""
    for node in body:
        yield node
        if isinstance(node, ast.If | ast.With | ast.AsyncWith):
            yield from _module_level(node.body)
            yield from _module_level(getattr(node, "orelse", []))
        elif isinstance(node, ast.Try):
            for block in (node.body, node.orelse, node.finalbody):
                yield from _module_level(block)
            for handler in node.handlers:
                yield from _module_level(handler.body)


def _imports(statements: Iterable[ast.AST], module: _Module) -> dict[str, str]:
    scope: dict[str, str] = {}
    for node in statements:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    scope[alias.asname] = alias.name
                else:
                    head = alias.name.split(".")[0]
                    scope[head] = head
        elif isinstance(node, ast.ImportFrom):
            base = _from_base(node, module)
            for alias in node.names:
                if alias.name != "*":
                    name = alias.asname or alias.name
                    scope[name] = f"{base}.{alias.name}" if base else alias.name
    return scope


def _from_base(node: ast.ImportFrom, module: _Module) -> str:
    if not node.level:
        return node.module or ""
    package = module.name if module.is_package else module.name.rpartition(".")[0]
    parts = package.split(".") if package else []
    parts = parts[: len(parts) - (node.level - 1)] if node.level > 1 else parts
    return ".".join([*parts, *([node.module] if node.module else [])])


def _dotted(expr: ast.expr) -> list[str] | None:
    parts: list[str] = []
    while isinstance(expr, ast.Attribute):
        parts.append(expr.attr)
        expr = expr.value
    if not isinstance(expr, ast.Name):
        return None
    return [expr.id, *reversed(parts)]


def _aliases(project: Index, module: _Module) -> None:
    """Module-level `alias = name` / `alias = module.attr` pointing into the project."""
    for node in _module_level(module.tree.body):
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1):
            continue
        target, parts = node.targets[0], _dotted(node.value)
        if isinstance(target, ast.Name) and parts and parts[0] in module.scope:
            resolved = _resolve(project, ".".join([module.scope[parts[0]], *parts[1:]]))
            if resolved in project.known:
                module.scope[target.id] = resolved


def _resolve(project: Index, dotted: str) -> str:
    """Follow re-exports (`pkg.name` imported into `pkg/__init__.py`) to the definition."""
    for _ in range(_MAX_HOPS):
        if dotted in project.known:
            return dotted
        head, _sep, name = dotted.rpartition(".")
        prefix, rest = head, [name]
        while prefix and prefix not in project.modules:
            prefix, _sep, last = prefix.rpartition(".")
            rest.insert(0, last)
        module = project.modules.get(prefix)
        if module is None or rest[0] not in module.scope:
            return dotted
        following = ".".join([module.scope[rest[0]], *rest[1:]])
        if following == dotted:
            return dotted
        dotted = following
    return dotted


def _class_bases(project: Index, module: _Module) -> None:
    def visit(body: list[ast.stmt], prefix: str) -> None:
        for node in body:
            if not isinstance(node, ast.ClassDef):
                continue
            resolved = []
            for base in node.bases:
                parts = _dotted(base)
                if parts and parts[0] in module.scope:
                    dotted = ".".join([module.scope[parts[0]], *parts[1:]])
                    resolved.append(_resolve(project, dotted))
            project.bases[f"{module.name}.{prefix}{node.name}"] = resolved
            visit(node.body, f"{prefix}{node.name}.")

    visit(module.tree.body, "")


def _member(project: Index, cls: str, name: str) -> str | None:
    for current in project.ancestors(cls):
        if f"{current}.{name}" in project.known:
            return f"{current}.{name}"
    return None


def _function_locals(node: _FunctionDef) -> set[str]:
    args = node.args
    names = {a.arg for a in [*args.posonlyargs, *args.args, *args.kwonlyargs]}
    names |= {a.arg for a in (args.vararg, args.kwarg) if a}
    for child in ast.walk(node):
        if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Store):
            names.add(child.id)
        elif isinstance(child, ast.arg):
            names.add(child.arg)
        elif isinstance(child, _FunctionDef | ast.ClassDef) and child is not node:
            names.add(child.name)
    return names


def _calls(project: Index, module: _Module) -> None:
    def visit(body: list[ast.stmt], prefix: str, cls: str | None) -> None:
        for node in body:
            if isinstance(node, ast.ClassDef):
                visit(node.body, f"{prefix}{node.name}.", f"{module.name}.{prefix}{node.name}")
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                caller = node_id("function", f"{module.name}.{prefix}{node.name}")
                _function_calls(project, module, node, caller, cls)

    visit(module.tree.body, "", None)


def _function_calls(
    project: Index, module: _Module, func: _FunctionDef, caller: str, cls: str | None
) -> None:
    local_imports = _imports(ast.walk(func), module)
    scope = {**module.scope, **local_imports}
    local = _function_locals(func) - set(local_imports)
    targets: set[str] = set()
    for call in (n for n in ast.walk(func) if isinstance(n, ast.Call)):
        parts = _dotted(call.func)
        if parts is None:
            continue
        head = parts[0]
        if head in ("self", "cls") and cls is not None and head in local:
            member = _member(project, cls, parts[1]) if len(parts) == 2 else None
            if member:
                targets.add(project.known[member])
            continue
        if head in scope and head not in local:
            dotted = _resolve(project, ".".join([scope[head], *parts[1:]]))
        elif head in local:
            continue
        else:
            dotted = ".".join(parts)
        if dotted in project.known and not project.known[dotted].startswith("module:"):
            targets.add(project.known[dotted])
        else:
            project.external.add(dotted)
            targets.add(node_id("external", dotted))
    project.edges += [Edge(caller, target, "calls") for target in sorted(targets)]
