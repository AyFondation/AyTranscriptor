"""
version: 5
path: tools/ay-integrity/src/ayintegrity/extractors/js_esm.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-210, AYI-FUN-240, AYI-FUN-330, AYI-FUN-530, AYI-TEC-120, AYI-TEC-130
Description: JavaScript ES modules read as text (never run): JSDoc `@requirements` attached to
             the following function, class, method or const function; exported names.
             Comments, strings, template literals and regex literals are masked before the
             declarations are searched, so their content can never look like code.
             The `js-esm` extractor plugin gives module, class and function nodes; with the
             `js` extra (tree-sitter) also `ui_handler` nodes, `calls` edges resolved within
             and across modules (relative imports) and `requests` edges from the functions of
             the API client to the routes of the contract. Calls that resolve to no function
             of the project are left out (browser and library APIs). Functions and methods
             carry the lines of their body, to link executed lines (JS coverage) to them.
"""

import posixpath
import re
from collections.abc import Mapping
from pathlib import Path

from ayintegrity.extractors.base import (
    CodeUnit,
    Edge,
    Extraction,
    ExtractOptions,
    Node,
    node_id,
    split_ids,
)
from ayintegrity.extractors.js_syntax import Module, analyse, available
from ayintegrity.extractors.operations import read_operations

_JSDOC = re.compile(r"/\*\*(?P<body>.*?)\*/", re.S)
_IDENT = r"[A-Za-z_$][\w$]*"
_TOP_DECL = re.compile(
    rf"(?P<export>export\s+(?:default\s+)?)?"
    rf"(?:(?:async\s+)?function\s*\*?\s*(?P<func>{_IDENT})"
    rf"|class\s+(?P<cls>{_IDENT})"
    rf"|(?:const|let|var)\s+(?P<const>{_IDENT})\s*=\s*(?:async\s+)?"
    rf"(?:function\b|\([^()]*\)\s*=>|{_IDENT}\s*=>))"
)
_METHOD = re.compile(
    rf"^\s*(?:static\s+)?(?:async\s+)?(?:get\s+|set\s+)?\*?\s*(?P<name>#?{_IDENT})\s*\([^()]*\)\s*\{{",
    re.M,
)
_EXPORT_LIST = re.compile(r"export\s*\{(?P<names>[^}]*)\}")
_KEYWORDS = {"if", "for", "while", "switch", "catch", "return", "function", "with", "else"}
_REGEX_PRECEDERS = set("(,=:[!&|?{};+-*%<>~^") | {""}


def mask(text: str) -> str:
    """Same-length copy with comments, strings, templates and regex literals blanked
    (newlines kept, so offsets and line numbers are unchanged). The expressions of template
    substitutions (`${…}`) are code: kept, with their own strings and nested templates masked.

    Requirements: AYI-FUN-210
    """
    out = list(text)
    n = len(text)

    def blank(start: int, end: int) -> None:
        for k in range(start, min(end, n)):
            if out[k] != "\n":
                out[k] = " "

    def template(i: int) -> int:
        """Mask the template starting at its backtick `i`; index after its closing one."""
        j = i + 1
        while j < n and text[j] != "`":
            if text[j] == "\\":
                blank(j, j + 2)
                j += 2
            elif text.startswith("${", j):
                blank(j, j + 2)
                j = code(j + 2, in_substitution=True)
                blank(j, j + 1)  # the closing brace
                j += 1
            else:
                blank(j, j + 1)
                j += 1
        return j + 1

    def code(i: int, in_substitution: bool = False) -> int:
        """Mask code from `i`; in a substitution, stop at its closing brace (index returned)."""
        last_significant = ""
        depth = 0
        while i < n:
            c = text[i]
            two = text[i : i + 2]
            if two == "//":
                end = text.find("\n", i)
                end = n if end < 0 else end
                blank(i, end)
                i = end
            elif two == "/*":
                end = text.find("*/", i + 2)
                end = n if end < 0 else end + 2
                blank(i, end)
                i = end
            elif c == "`":
                i = template(i)
                last_significant = c
            elif c in "'\"":
                j = i + 1
                while j < n and text[j] != c:
                    j += 2 if text[j] == "\\" else 1
                blank(i + 1, j)
                i = j + 1
                last_significant = c
            elif c == "/" and last_significant in _REGEX_PRECEDERS:
                j, in_class = i + 1, False
                while j < n and text[j] != "\n" and (in_class or text[j] != "/"):
                    if text[j] == "\\":
                        j += 1
                    elif text[j] == "[":
                        in_class = True
                    elif text[j] == "]":
                        in_class = False
                    j += 1
                blank(i + 1, j)
                i = j + 1
                last_significant = "/"
            else:
                if c == "{":
                    depth += 1
                elif c == "}":
                    if in_substitution and depth == 0:
                        return i
                    depth -= 1
                if not c.isspace():
                    last_significant = c if not (c.isalnum() or c in "_$") else "a"
                    if c.isalpha():  # keywords after which a regex may start
                        word = re.match(r"[A-Za-z]+", text[i:])
                        if word and word.group() in {"return", "typeof", "case", "in", "of"}:
                            last_significant = ""
                            i += len(word.group())
                            continue
                i += 1
        return n

    code(0)
    return "".join(out)


def _line(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _jsdoc_refs(text: str, tag: str) -> dict[int, list[str]]:
    """Map: offset of the first code character after a JSDoc block → ids of its tag."""
    result: dict[int, list[str]] = {}
    for match in _JSDOC.finditer(text):
        ids: list[str] = []
        for raw in match["body"].splitlines():
            line = raw.strip().lstrip("*").strip()
            if line.startswith(tag):
                ids.extend(split_ids(line[len(tag) :]))
        after = match.end()
        while after < len(text) and text[after].isspace():
            after += 1
        result[after] = ids
    return result


def _block_end(masked: str, open_brace: int) -> int:
    depth = 0
    for k in range(open_brace, len(masked)):
        if masked[k] == "{":
            depth += 1
        elif masked[k] == "}":
            depth -= 1
            if depth == 0:
                return k
    return len(masked)


def _depth_map(masked: str) -> list[int]:
    depths, depth = [], 0
    for ch in masked:
        depths.append(depth)
        depth += 1 if ch == "{" else -1 if ch == "}" else 0
    return depths


def _closing(masked: str, start: int, opening: str, closing: str) -> int:
    depth = 0
    for k in range(start, len(masked)):
        if masked[k] == opening:
            depth += 1
        elif masked[k] == closing:
            depth -= 1
            if depth == 0:
                return k
    return len(masked)


def _first_code(text: str, start: int) -> int:
    while start < len(text) and text[start].isspace():
        start += 1
    return start


def body_lines(text: str, masked: str, after: int) -> tuple[int, int] | None:
    """First and last line of the body of the function whose parameters follow `after`:
    a block from its first statement (or its brace line when the statement shares it) to its
    closing brace; an arrow expression body on the line where it starts.

    Requirements: AYI-FUN-330
    """
    opening = masked.find("(", after)
    if opening < 0:
        return None
    position = _first_code(masked, _closing(masked, opening, "(", ")") + 1)
    if masked.startswith("=>", position):
        position = _first_code(masked, position + 2)
    if position >= len(masked):
        return None
    if masked[position] != "{":
        line = _line(text, position)
        return (line, line)
    end = _block_end(masked, position)
    inner = _first_code(masked, position + 1)
    first = _line(text, inner if inner < end else position)
    return (first, _line(text, end))


def code_units(text: str, rel: str, tag: str) -> list[CodeUnit]:
    """Top-level functions, classes, const functions and class methods with JSDoc references.

    Public: exported (directly or through `export { … }`); methods of an exported class are
    public unless private (`#name`, `_name`) and inherit the class references.

    Requirements: AYI-FUN-210, AYI-FUN-240
    """
    masked = mask(text)
    depths = _depth_map(masked)
    docs = _jsdoc_refs(text, tag)
    exported = {
        name.split(" as ")[0].strip()
        for match in _EXPORT_LIST.finditer(masked)
        for name in match["names"].split(",")
        if name.strip()
    }
    units: list[CodeUnit] = []
    for match in _TOP_DECL.finditer(masked):
        start = match.start()
        if depths[start] != 0 or (
            start > 0 and (masked[start - 1].isalnum() or masked[start - 1] in "_$.")
        ):
            continue
        name = match["func"] or match["cls"] or match["const"]
        public = bool(match["export"]) or name in exported
        refs = docs.get(start, [])
        if match["cls"]:
            units.append(CodeUnit(name, "class", rel, _line(text, start), public, refs))
            body_start = masked.find("{", match.end())
            if body_start < 0:
                continue
            body_end = _block_end(masked, body_start)
            for method in _METHOD.finditer(masked, body_start + 1, body_end):
                m_name = method["name"]
                text_of_match = method.group()
                m_offset = method.start() + len(text_of_match) - len(text_of_match.lstrip())
                if m_name in _KEYWORDS or depths[m_offset] != 1:
                    continue
                units.append(
                    CodeUnit(
                        f"{name}.{m_name}",
                        "method",
                        rel,
                        _line(text, m_offset),
                        public and not m_name.startswith(("#", "_")),
                        docs.get(m_offset, []),
                        list(refs),
                        body=body_lines(text, masked, m_offset),
                    )
                )
        else:
            after = match.start("func") if match["func"] else match.end("const")
            units.append(
                CodeUnit(
                    name,
                    "function",
                    rel,
                    _line(text, start),
                    public,
                    refs,
                    body=body_lines(text, masked, after),
                )
            )
    return units


class JsEsmExtractor:
    """The `js-esm` extractor: references, module, class and function nodes; handlers, calls
    and requests when the `js` extra is installed.

    Requirements: AYI-TEC-120, AYI-FUN-210, AYI-FUN-530
    """

    name = "js-esm"
    suffixes: tuple[str, ...] = (".js", ".mjs")

    def extract(self, sources: Mapping[str, str], options: ExtractOptions) -> Extraction:
        """Read every module as text (never run it).

        Requirements: AYI-TEC-120, AYI-TEC-130, AYI-FUN-530
        """
        result = Extraction()
        for rel, text in sorted(sources.items()):
            module = node_id("module", rel)
            result.units.append(CodeUnit("<module>", "module", rel, 1, False, node=module))
            result.nodes.append(Node(module, "module", rel, rel, 1))
            for unit in code_units(text, rel, options.js_tag):
                kind = "class" if unit.kind == "class" else "function"
                unit.node = node_id(kind, f"{rel}::{unit.qualname}")
                result.units.append(unit)
                result.nodes.append(
                    Node(unit.node, kind, unit.qualname, rel, unit.line, {"public": unit.public})
                )
        if available():
            _syntax_graph(sources, options, result)
        return result


def resolve_import(rel: str, source: str) -> str | None:
    """Project path of a relative import specifier (`./x.js`, `../y.mjs`), else None.

    Requirements: AYI-FUN-530
    """
    if not source.startswith(("./", "../")):
        return None
    return posixpath.normpath(posixpath.join(posixpath.dirname(rel), source))


def _syntax_graph(sources: Mapping[str, str], options: ExtractOptions, result: Extraction) -> None:
    modules = {rel: analyse(text) for rel, text in sorted(sources.items())}
    known = {n.id for n in result.nodes}
    for rel, module in modules.items():
        for scope in module.scopes:
            if scope.kind == "handler":
                handler = node_id("ui_handler", f"{rel}::{scope.qualname}")
                result.nodes.append(Node(handler, "ui_handler", scope.qualname, rel, scope.line))
                known.add(handler)
    for rel, module in modules.items():
        for scope in module.scopes:
            kind = "ui_handler" if scope.kind == "handler" else "function"
            source = node_id(kind, f"{rel}::{scope.qualname}")
            for call in scope.calls:
                target = _resolve_call(rel, module, scope.cls, call, modules)
                if target in known and target != source:
                    result.edges.append(Edge(source, target, "calls"))
    client = options.api_client
    if client in modules and options.openapi_file:
        operations = read_operations(Path(options.root) / options.openapi_file)
        for exported, local in sorted(modules[client].exports.items()):
            operation = operations.get(exported)
            function = node_id("function", f"{client}::{local}")
            if operation is None or function not in known:
                continue
            route = node_id("http_route", operation.key)
            attrs = {
                "method": operation.method,
                "path": operation.path,
                "operation_id": operation.operation_id,
            }
            result.nodes.append(Node(route, "http_route", operation.key, attrs=attrs))
            result.edges.append(Edge(function, route, "requests"))


def _resolve_call(
    rel: str, module: Module, cls: str | None, call: tuple[str, ...], modules: Mapping[str, Module]
) -> str | None:
    if call[0] == "this":
        return node_id("function", f"{rel}::{cls}.{call[1]}") if cls else None
    if call[0] == "name":
        name = call[1]
        if name not in module.imports:
            return node_id("function", f"{rel}::{name}")
        source, imported = module.imports[name]
        target = resolve_import(rel, source)
        if target is None or target not in modules or imported == "*":
            return None
        local = (
            modules[target].default
            if imported == "default"
            else modules[target].exports.get(imported)
        )
        return node_id("function", f"{target}::{local}") if local else None
    obj, prop = call[1], call[2]
    source, imported = module.imports.get(obj, ("", ""))
    target = resolve_import(rel, source)
    if imported != "*" or target is None or target not in modules:
        return None
    local = modules[target].exports.get(prop)
    return node_id("function", f"{target}::{local}") if local else None
