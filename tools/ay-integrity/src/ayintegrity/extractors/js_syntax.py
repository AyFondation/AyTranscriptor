"""
version: 2
path: tools/ay-integrity/src/ayintegrity/extractors/js_syntax.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-530, AYI-FUN-440, AYI-TEC-130, AYI-TEC-410
Description: syntax analysis of one JavaScript ES module with tree-sitter (optional extra `js`;
             the module is parsed, never run): imports and exports, functions and class
             methods with the calls they make, event handlers (`addEventListener`, `on<event>`
             assignments) named after element and event, HTTP requests written in a statically
             readable form, URLs returned by client functions (URL builders), and every
             access to the API (HTTP call or `/api/` literal) with its enclosing function
             (R002 outside the client, R003 for unchecked accesses inside it).

             Requests: `fetch(URL, {method, body})` and `new EventSource(URL)` with a string or
             template literal URL (`${…}` segments are path parameters, `?key=` pairs query
             parameters); or any call passing `ROUTES.<operationId>` (or `ROUTES["…"]`) followed
             by an options object `{path: {…}, query: {…}, body}`.
"""

import re
from dataclasses import dataclass, field
from importlib.util import find_spec
from typing import Any

FUNCTION_VALUES = {"arrow_function", "function_expression", "generator_function"}
FUNCTION_DECLS = {"function_declaration", "generator_function_declaration"}
_ON_EVENT = re.compile(r"^on(?P<event>[a-z]+)$")
_QUERY_KEY = re.compile(r"(?:^|&)(?P<key>[^=&]+)=")
_GLOBALS = {"window", "globalThis", "self"}
API_PREFIX = "/api/"


def available() -> bool:
    """tree-sitter and its JavaScript grammar are installed (extra `js`).

    Requirements: AYI-TEC-410
    """
    return find_spec("tree_sitter") is not None and find_spec("tree_sitter_javascript") is not None


def _parser() -> Any:  # not cached: cheap, and a cache hides it from per-test coverage
    import tree_sitter_javascript
    from tree_sitter import Language, Parser

    return Parser(Language(tree_sitter_javascript.language()))


@dataclass
class Request:
    """An HTTP request written in a client function.

    `method` and `segments` come from a literal URL (`fetch` / `EventSource`); with the route
    form they are `None` and `route` names the operation used.

    Requirements: AYI-FUN-440
    """

    line: int
    method: str | None = None
    segments: list[str | None] | None = None  # literal path segments, None for a parameter
    params: list[str | None] = field(default_factory=list)  # path parameter names as written
    query: list[str] = field(default_factory=list)
    body: bool = False
    route: str | None = None
    key: tuple[int, int] | None = None  # span of the literal URL (None in the route form)


@dataclass
class Scope:
    """A function, class method or event handler, with the calls and requests of its body.

    Calls: `("name", f)`, `("member", object, property)` or `("this", property)`.

    Requirements: AYI-FUN-530
    """

    qualname: str
    kind: str  # "function" | "handler"
    line: int
    cls: str | None = None
    calls: list[tuple[str, ...]] = field(default_factory=list)
    requests: list[Request] = field(default_factory=list)
    urls: list[Request] = field(default_factory=list)  # returned `/api/…` literals (GET)


@dataclass
class Access:
    """One access to the API: `fetch`, `EventSource`, `XMLHttpRequest` or `/api/` literal.

    `key` is the span of the URL argument for a call (of the literal itself otherwise), so an
    access matches the `Request.key` of the request it belongs to.

    Requirements: AYI-FUN-440
    """

    line: int
    what: str
    key: tuple[int, int]
    function: str | None  # innermost named enclosing function
    call: bool = False  # `fetch` / `EventSource`
    literal: bool = False  # call with a string or template literal URL


@dataclass
class Module:
    """What the analysis of one module found.

    Requirements: AYI-FUN-530, AYI-FUN-440
    """

    imports: dict[str, tuple[str, str]] = field(default_factory=dict)  # local → (source, name)
    exports: dict[str, str] = field(default_factory=dict)  # exported function → local name
    default: str | None = None  # local name of the default export
    scopes: list[Scope] = field(default_factory=list)
    http: list[tuple[int, str]] = field(default_factory=list)  # (line, what) for R002
    accesses: list[Access] = field(default_factory=list)
    route_calls: dict[str, list[bool]] = field(default_factory=dict)  # f → route as 1st arg?


def _line(node: Any) -> int:
    return int(node.start_point[0]) + 1


def _text(node: Any) -> str:
    return bytes(node.text).decode("utf-8", errors="replace")


def _key(node: Any) -> tuple[int, int]:
    return (int(node.start_byte), int(node.end_byte))


def _walk(node: Any) -> Any:
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(reversed(current.named_children))


def _string_value(node: Any) -> str | None:
    if node is None or node.type != "string":
        return None
    return "".join(_text(c) for c in node.named_children)


def _field(node: Any, name: str) -> Any:
    return node.child_by_field_name(name)


def _args(node: Any) -> list[Any]:
    arguments = _field(node, "arguments")
    return list(arguments.named_children) if arguments is not None else []


def analyse(text: str) -> Module:
    """Analyse one module (requires the `js` extra: check `available()` first).

    Requirements: AYI-FUN-530, AYI-FUN-440, AYI-TEC-130
    """
    root = _parser().parse(text.encode("utf-8")).root_node
    module = Module()
    routes = {"ROUTES"}
    for statement in root.named_children:
        if statement.type == "import_statement":
            _import(statement, module)
    routes |= {local for local, (_s, name) in module.imports.items() if name == "ROUTES"}
    handled: set[tuple[int, int]] = set()
    for node in _walk(root):
        handler = _handler(node)
        if handler is not None:
            name, target = handler
            scope = Scope(name, "handler", _line(node), _enclosing_class(node))
            if target.type in FUNCTION_VALUES:
                handled.add(_key(target))
                _body(_field(target, "body"), scope, handled, routes)
            else:
                call = _callee(target)
                if call:
                    scope.calls.append(call)
            module.scopes.append(scope)
    _number_duplicates([s for s in module.scopes if s.kind == "handler"])
    for statement in root.named_children:
        _top_level(statement, module, handled, routes)
    module.accesses = _accesses(root)
    module.http = [(access.line, access.what) for access in module.accesses]
    for node in _walk(root):
        function = _field(node, "function") if node.type == "call_expression" else None
        if function is not None and function.type == "identifier":
            args = _args(node)
            routed = bool(args) and _route_of(args[0], routes) is not None
            module.route_calls.setdefault(_text(function), []).append(routed)
    return module


def _import(statement: Any, module: Module) -> None:
    source = _string_value(_field(statement, "source"))
    clause = next((c for c in statement.named_children if c.type == "import_clause"), None)
    if source is None or clause is None:
        return
    for part in clause.named_children:
        if part.type == "identifier":
            module.imports[_text(part)] = (source, "default")
        elif part.type == "namespace_import":
            module.imports[_text(part.named_children[0])] = (source, "*")
        elif part.type == "named_imports":
            for spec in part.named_children:
                name, alias = _field(spec, "name"), _field(spec, "alias")
                module.imports[_text(alias or name)] = (source, _text(name))


def _top_level(
    statement: Any, module: Module, handled: set[tuple[int, int]], routes: set[str]
) -> None:
    exported = statement.type == "export_statement"
    default = exported and any(c.type == "default" for c in statement.children)
    declaration = _field(statement, "declaration") if exported else statement
    if exported and declaration is None:
        value = _field(statement, "value")
        if default and value is not None and value.type == "identifier":
            module.default = _text(value)
        for clause in (c for c in statement.named_children if c.type == "export_clause"):
            for spec in clause.named_children:
                name, alias = _field(spec, "name"), _field(spec, "alias")
                module.exports[_text(alias or name)] = _text(name)
        if default and value is not None and value.type in FUNCTION_DECLS:
            declaration = value
        else:
            return
    if declaration is None:
        return
    if declaration.type in FUNCTION_DECLS:
        name = _text(_field(declaration, "name"))
        _function(module, name, declaration, None, handled, routes)
        if default:
            module.default = name
        elif exported:
            module.exports[name] = name
    elif declaration.type in {"lexical_declaration", "variable_declaration"}:
        for declarator in declaration.named_children:
            value = _field(declarator, "value")
            name_node = _field(declarator, "name")
            if value is not None and value.type in FUNCTION_VALUES and name_node is not None:
                name = _text(name_node)
                _function(module, name, value, None, handled, routes)
                if exported:
                    module.exports[name] = name
    elif declaration.type == "class_declaration":
        cls = _text(_field(declaration, "name"))
        body = _field(declaration, "body")
        for member in body.named_children if body is not None else []:
            if member.type == "method_definition":
                method = _text(_field(member, "name"))
                _function(module, f"{cls}.{method}", member, cls, handled, routes)


def _function(
    module: Module,
    qualname: str,
    node: Any,
    cls: str | None,
    handled: set[tuple[int, int]],
    routes: set[str],
) -> None:
    scope = Scope(qualname, "function", _line(node), cls)
    _body(_field(node, "body"), scope, handled, routes)
    module.scopes.append(scope)


def _body(body: Any, scope: Scope, handled: set[tuple[int, int]], routes: set[str]) -> None:
    """Calls and requests of a body; inline handler functions belong to their handler."""
    if body is None:
        return
    url = _api_url(body)  # arrow function with an expression body
    if url is not None:
        scope.urls.append(url)
    stack = [body]
    while stack:
        node = stack.pop()
        if node is not body and _key(node) in handled:
            continue
        if node.type == "call_expression":
            call = _callee(_field(node, "function"))
            if call:
                scope.calls.append(call)
            request = _request(node, routes)
            if request is not None:
                scope.requests.append(request)
        elif node.type == "new_expression":
            request = _request(node, routes)
            if request is not None:
                scope.requests.append(request)
        elif node.type == "return_statement" and node.named_children:
            url = _api_url(node.named_children[0])
            if url is not None:
                scope.urls.append(url)
        stack.extend(reversed(node.named_children))


def _api_start(node: Any) -> bool:
    """A string or template literal starting with the API prefix."""
    if node is None or node.type not in {"string", "template_string"}:
        return False
    first = node.named_children[0] if node.named_children else None
    start = _text(first) if first is not None and first.type == "string_fragment" else ""
    return start.startswith(API_PREFIX)


def _api_url(node: Any) -> Request | None:
    """A returned `/api/…` literal, read as a GET request (URL builder)."""
    if not _api_start(node):
        return None
    url = _url(node)
    return None if url is None else Request(_line(node), "GET", *url, key=_key(node))


def _callee(node: Any) -> tuple[str, ...] | None:
    if node is None:
        return None
    if node.type == "identifier":
        return ("name", _text(node))
    if node.type == "member_expression":
        obj, prop = _field(node, "object"), _field(node, "property")
        if obj.type == "this":
            return ("this", _text(prop))
        if obj.type == "identifier":
            return ("member", _text(obj), _text(prop))
    return None


def _enclosing_class(node: Any) -> str | None:
    parent = node.parent
    while parent is not None:
        if parent.type in {"class_declaration", "class"}:
            name = _field(parent, "name")
            return _text(name) if name is not None else None
        parent = parent.parent
    return None


def _element(node: Any) -> str:
    """Readable name of the element a handler is registered on."""
    if node.type in {"identifier", "member_expression", "this"}:
        return _text(node)
    if node.type == "call_expression":
        function = _field(node, "function")
        args = _args(node)
        value = _string_value(args[0]) if args else None
        if function is not None and function.type == "member_expression" and value:
            method = _text(_field(function, "property"))
            if method == "getElementById":
                return f"#{value}"
            if method in {"querySelector", "querySelectorAll", "closest"}:
                return value
    return "<element>"


def _handler(node: Any) -> tuple[str, Any] | None:
    """`(element.event, handler expression)` when `node` registers an event handler."""
    if node.type == "call_expression":
        function = _field(node, "function")
        if function is None or function.type != "member_expression":
            return None
        if _text(_field(function, "property")) != "addEventListener":
            return None
        args = _args(node)
        event = _string_value(args[0]) if args else None
        if event is None or len(args) < 2:
            return None
        return f"{_element(_field(function, 'object'))}.{event}", args[1]
    if node.type == "assignment_expression":
        left, right = _field(node, "left"), _field(node, "right")
        if left is None or right is None or left.type != "member_expression":
            return None
        match = _ON_EVENT.match(_text(_field(left, "property")))
        if match is None or right.type == "null":
            return None
        return f"{_element(_field(left, 'object'))}.{match['event']}", right
    return None


def _number_duplicates(handlers: list[Scope]) -> None:
    seen: dict[str, int] = {}
    for scope in handlers:
        seen[scope.qualname] = seen.get(scope.qualname, 0) + 1
        if seen[scope.qualname] > 1:
            scope.qualname = f"{scope.qualname}#{seen[scope.qualname]}"


# --- requests --------------------------------------------------------------------------------


def _is_fetch(node: Any) -> bool:
    function = _field(node, "function")
    if function is None:
        return False
    if function.type == "identifier":
        return _text(function) == "fetch"
    if function.type == "member_expression":
        obj = _field(function, "object")
        return _text(_field(function, "property")) == "fetch" and _text(obj) in _GLOBALS
    return False


def _is_event_source(node: Any) -> bool:
    constructor = _field(node, "constructor")
    return constructor is not None and _text(constructor) in {
        "EventSource",
        *(f"{g}.EventSource" for g in _GLOBALS),
    }


def _route_of(node: Any, routes: set[str]) -> str | None:
    """Operation id named by `ROUTES.<id>` / `ROUTES["<id>"]` (possibly followed by `.path`)."""
    while node is not None and node.type in {"member_expression", "subscript_expression"}:
        obj = _field(node, "object")
        if obj.type == "identifier" and _text(obj) in routes:
            if node.type == "member_expression":
                return _text(_field(node, "property"))
            return _string_value(_field(node, "index"))
        node = obj
    return None


def _object_keys(node: Any) -> dict[str, Any]:
    keys: dict[str, Any] = {}
    if node is None or node.type != "object":
        return keys
    for member in node.named_children:
        if member.type == "pair":
            key = _field(member, "key")
            name = _string_value(key) if key.type == "string" else _text(key)
            keys[name or ""] = _field(member, "value")
        elif member.type == "shorthand_property_identifier":
            keys[_text(member)] = member
    return keys


def _request(node: Any, routes: set[str]) -> Request | None:
    args = _args(node)
    for index, arg in enumerate(args):
        route = _route_of(arg, routes)
        if route is not None:
            following = [a for a in args[index + 1 :] if a.type == "object"]
            options = _object_keys(following[0] if following else None)
            return Request(
                _line(node),
                route=route,
                params=list(_object_keys(options.get("path")).keys()),
                query=list(_object_keys(options.get("query")).keys()),
                body="body" in options,
            )
    if node.type == "new_expression":
        if not _is_event_source(node) or not args:
            return None
        url = _url(args[0])
        return None if url is None else Request(_line(node), "GET", *url, key=_key(args[0]))
    if not _is_fetch(node) or not args:
        return None
    url = _url(args[0])
    if url is None:
        return None
    options = _object_keys(args[1] if len(args) > 1 else None)
    method = _string_value(options.get("method")) or "GET"
    return Request(_line(node), method.upper(), *url, body="body" in options, key=_key(args[0]))


def _sub_name(node: Any) -> str | None:
    if node.type == "identifier":
        return _text(node)
    if node.type == "member_expression":
        return _text(_field(node, "property"))
    if node.type == "call_expression":
        args = _args(node)
        return _sub_name(args[0]) if args else None
    return None


def _url(node: Any) -> tuple[list[str | None], list[str | None], list[str]] | None:
    """Path segments, path parameter names and query keys of a literal URL."""
    parts: list[str | tuple[str | None]] = []
    if node.type == "string":
        parts.append(_string_value(node) or "")
    elif node.type == "template_string":
        for child in node.named_children:
            if child.type == "template_substitution":
                inner = child.named_children
                parts.append((_sub_name(inner[0]) if inner else None,))
            else:
                parts.append(_text(child))
    else:
        return None
    path: list[str | tuple[str | None]] = []
    query = ""
    for index, part in enumerate(parts):
        if isinstance(part, str) and "?" in part:
            before, after = part.split("?", 1)
            path.append(before)
            query = after + "".join(p if isinstance(p, str) else "{}" for p in parts[index + 1 :])
            break
        path.append(part)
    segments: list[str | None] = []
    params: list[str | None] = []
    current: list[str | tuple[str | None]] = []
    for part in [*path, "/"]:
        pieces: list[str | tuple[str | None]] = (
            [*part.split("/")] if isinstance(part, str) else [part]
        )
        for position, piece in enumerate(pieces):
            if position > 0:
                if len(current) == 1 and isinstance(current[0], tuple):
                    segments.append(None)
                    params.append(current[0][0])
                else:
                    segments.append("".join(p if isinstance(p, str) else "{}" for p in current))
                current = []
            if piece != "":
                current.append(piece)
    return segments, params, [m["key"] for m in _QUERY_KEY.finditer(query)]


def _enclosing_function(node: Any) -> str | None:
    """Qualified name of the innermost named function around `node` (as in `Scope`)."""
    parent = node.parent
    while parent is not None:
        if parent.type in FUNCTION_DECLS:
            return _text(_field(parent, "name"))
        outer = parent.parent
        if (
            parent.type in FUNCTION_VALUES
            and outer is not None
            and outer.type == "variable_declarator"
        ):
            return _text(_field(outer, "name"))
        if parent.type == "method_definition":
            cls = _enclosing_class(parent)
            return f"{cls}.{_text(_field(parent, 'name'))}" if cls else None
        parent = parent.parent
    return None


def _accesses(root: Any) -> list[Access]:
    """Every access to the API of the module (allowed only in the client, R002; checked
    there, R003)."""
    found: list[Access] = []
    for node in _walk(root):
        call = (node.type == "call_expression" and _is_fetch(node)) or (
            node.type == "new_expression" and _is_event_source(node)
        )
        if call:
            args = _args(node)
            url = args[0] if args else node
            found.append(
                Access(
                    _line(node),
                    "`fetch` call" if node.type == "call_expression" else "`EventSource`",
                    _key(url),
                    _enclosing_function(node),
                    call=True,
                    literal=url.type in {"string", "template_string"},
                )
            )
        elif node.type == "identifier" and _text(node) == "XMLHttpRequest":
            found.append(
                Access(_line(node), "`XMLHttpRequest`", _key(node), _enclosing_function(node))
            )
        elif _api_start(node):
            found.append(
                Access(
                    _line(node), f"API path {_text(node)}", _key(node), _enclosing_function(node)
                )
            )
    return found
