"""
version: 2
path: tools/ay-integrity/src/ayintegrity/contracts/client.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-440, AYI-TEC-410
Description: the API client checks against the committed OpenAPI document (needs the `js`
             extra). Every exported function of the client module is named after an
             `operationId` (R001) and requests it as the contract says: method, path
             parameters, query parameters, body (R003); a returned `/api/…` URL (URL builder)
             is checked as a GET of its operation; every other access to the API in the client
             is an R003 error — no access at all in a client function, `fetch` /
             `EventSource` with a computed URL outside the shared helper (a non-exported
             function every call of which passes a route), `XMLHttpRequest`, `/api/` literal
             outside a checked request or URL; every operation has a client function
             unless allow-listed as `METHOD /path` (R004, warning); no other JavaScript file of
             the code paths makes an HTTP call or holds an `/api/` literal (R002). Path
             parameter names are compared without case and underscores (`itemId` = `item_id`);
             query parameter names exactly (they are sent as written).
"""

from ayintegrity.core.config import Config, ConfigError
from ayintegrity.core.extras import require
from ayintegrity.core.findings import Finding
from ayintegrity.core.references import walk_files
from ayintegrity.core.rules import finding
from ayintegrity.extractors.js_syntax import Access, Module, Request, analyse
from ayintegrity.extractors.operations import Operation, read_operations

JS_SUFFIXES = (".js", ".mjs")


def client_configured(config: Config) -> bool:
    """An API client module is configured (its checks then run in `check`).

    Requirements: AYI-FUN-440
    """
    return bool(config.contracts["api_client"])


def check_client(config: Config) -> list[Finding]:
    """R001-R004 findings. Raises `MissingExtra` without the `js` extra and `ConfigError`
    when the client module or the OpenAPI document is missing.

    Requirements: AYI-FUN-440, AYI-TEC-410
    """
    require("tree_sitter_javascript", "js", "the API client checks (R001-R004)")
    client = str(config.contracts["api_client"])
    openapi_file = config.contracts["openapi_file"]
    if not openapi_file or not (config.root / openapi_file).is_file():
        raise ConfigError(
            "tool.ayintegrity.contracts.openapi_file: the committed OpenAPI document is "
            "required for the API client checks"
        )
    if not (config.root / client).is_file():
        raise ConfigError(f"tool.ayintegrity.contracts.api_client: {client} not found")
    operations = read_operations(config.root / openapi_file)
    module = analyse((config.root / client).read_text(encoding="utf-8"))
    functions = {s.qualname: s for s in module.scopes if s.kind == "function"}
    findings: list[Finding] = []
    named: set[str] = set()
    checked: set[tuple[int, int]] = set()
    accessing = {access.function for access in module.accesses}
    for exported, local in sorted(module.exports.items()):
        scope = functions.get(local)
        if scope is None:
            continue
        named.add(exported)
        checked |= {r.key for r in scope.requests + scope.urls if r.key is not None}
        operation = operations.get(exported)
        if operation is None:
            findings.append(
                finding(
                    "R001",
                    client,
                    scope.line,
                    f"client function `{exported}` matches no operationId of {openapi_file}",
                )
            )
            continue
        if not scope.requests and not scope.urls and local not in accessing:
            findings.append(
                finding(
                    "R003",
                    client,
                    scope.line,
                    f"`{exported}`: makes no request and returns no API URL",
                )
            )
        for request in scope.requests + scope.urls:
            findings += [
                finding("R003", client, request.line, f"`{exported}`: {message}")
                for message in differences(operation, request)
            ]
    findings += [
        finding("R003", client, access.line, message)
        for access, message in unchecked_accesses(module, checked)
    ]
    allowed = set(config.contracts["allow_unused_operations"])
    findings += [
        finding(
            "R004",
            str(openapi_file),
            1,
            f"operation `{operation_id}` ({operation.key}) has no client function in {client}",
        )
        for operation_id, operation in sorted(operations.items())
        if operation_id not in named and operation.key not in allowed
    ]
    skipped = {client, str(config.contracts["js_contracts"] or "")}
    for rel in walk_files(config, list(config.trace["code_paths"])):
        if rel.endswith(JS_SUFFIXES) and rel not in skipped:
            module = analyse((config.root / rel).read_text(encoding="utf-8", errors="replace"))
            findings += [
                finding("R002", rel, line, f"{what} outside the API client {client}")
                for line, what in module.http
            ]
    return findings


def unchecked_accesses(module: Module, checked: set[tuple[int, int]]) -> list[tuple[Access, str]]:
    """Accesses to the API in the client that no R003 comparison covers (AYI-FUN-440.7).

    Requirements: AYI-FUN-440
    """
    exported = set(module.exports.values())
    calls = {access.key for access in module.accesses if access.call}
    found: list[tuple[Access, str]] = []
    for access in module.accesses:
        if access.key in checked or (not access.call and access.key in calls):
            continue  # checked, or the literal URL of a call reported once with its call
        if access.call and not access.literal:
            routed = module.route_calls.get(access.function or "", [])
            if access.function not in exported and routed and all(routed):
                continue  # the shared helper: every call of it names a route
            found.append(
                (
                    access,
                    f"{access.what} with a computed URL outside the shared helper "
                    "(a non-exported function every call of which passes a route)",
                )
            )
        elif access.what == "`XMLHttpRequest`":
            found.append((access, "`XMLHttpRequest` cannot be checked: use `fetch`"))
        else:
            found.append(
                (
                    access,
                    f"{access.what} is not checked: not a request or URL of an exported "
                    "client function",
                )
            )
    return found


def _norm(name: str) -> str:
    return name.replace("_", "").lower()


def differences(operation: Operation, request: Request) -> list[str]:
    """How a request written in a client function differs from its operation (R003).

    Requirements: AYI-FUN-440
    """
    if request.route is not None and request.route != operation.operation_id:
        return [f"uses the route of `{request.route}`, not its own operation ({operation.key})"]
    found: list[str] = []
    expected = operation.path_params
    if request.route is None:
        if request.method != operation.method:
            found.append(f"uses {request.method}, the operation is {operation.key}")
        written = request.segments or []
        if len(written) != len(operation.segments) or any(
            (w is None) != (o is None) or (w is not None and w != o)
            for w, o in zip(written, operation.segments, strict=False)
        ):
            shown = "/".join("{…}" if s is None else s for s in written)
            found.append(f"path {shown} does not match {operation.path}")
        elif any(
            w is not None and _norm(w) != _norm(e)
            for w, e in zip(request.params, expected, strict=False)
        ):
            found.append(
                f"path parameters ({', '.join(p or '…' for p in request.params)}) differ from "
                f"({', '.join(expected)})"
            )
    elif sorted(_norm(p or "") for p in request.params) != sorted(_norm(e) for e in expected):
        shown = ", ".join(p or "…" for p in request.params)
        found.append(f"path parameters ({shown}) differ from ({', '.join(expected)})")
    found += [
        f"unknown query parameter `{key}`"
        + (f" (expected one of: {', '.join(operation.query)})" if operation.query else "")
        for key in request.query
        if key not in operation.query
    ]
    if request.body and not operation.body:
        found.append(f"sends a body, the operation {operation.key} takes none")
    elif not request.body and operation.body_required:
        found.append(f"sends no body, the operation {operation.key} requires one")
    return found
