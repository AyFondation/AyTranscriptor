"""
version: 1
path: tools/ay-integrity/src/ayintegrity/contracts/runtime.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-340
Description: runtime contract validation (R030) — an HTTP exchange seen by the browser during a
             functional test, checked against the committed OpenAPI document: the operation
             (method + path template), the documented response status, the JSON request body
             and the JSON response body against their schemas. Requests outside the API (no
             operation path shares the API prefix — the leading path segments common to every
             operation) are not exchanges of the contract; those under the prefix must match an
             operation. Non-JSON bodies (audio, event streams) are not validated.

             The schema check is built in (no dependency) and covers what describes data
             shapes in OpenAPI 3.0/3.1 documents: `$ref` to `#/components/…`, `type` (a list
             included, `nullable`), `properties`, `required`, `additionalProperties`, `items`,
             `enum`, `const`, `anyOf`, `oneOf`, `allOf`. Value constraints (`minimum`,
             `maxLength`, `pattern`, `format`…) are not checked.
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ayintegrity.extractors.operations import Operation, read_operations

_TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "number": (int, float),
    "integer": (int,),
    "boolean": (bool,),
    "array": (list,),
    "object": (dict,),
    "null": (type(None),),
}


@dataclass
class Exchange:
    """One request and its response, as the browser saw them.

    Requirements: AYI-FUN-340
    """

    method: str
    path: str  # URL path, without query
    status: int
    request_type: str = ""  # content types (may carry `; charset=…`)
    request_body: bytes | None = None
    response_type: str = ""
    response_body: bytes | None = None


@dataclass
class Contract:
    """The operations and schemas of the committed OpenAPI document.

    Requirements: AYI-FUN-340
    """

    document: dict[str, Any]
    operations: list[Operation]
    prefix: str
    _patterns: list[tuple[re.Pattern[str], Operation]] = field(default_factory=list)

    def operation(self, method: str, path: str) -> Operation | None:
        """The operation of a request, else None.

        Requirements: AYI-FUN-340
        """
        for pattern, operation in self._patterns:
            if operation.method == method and pattern.fullmatch(path):
                return operation
        return None


def load_contract(path: Path) -> Contract:
    """Read the OpenAPI document (operations without operationId are skipped, as in R001).

    Requirements: AYI-FUN-340
    """
    document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    operations = sorted(read_operations(path).values(), key=lambda o: o.key)
    patterns = [
        (
            re.compile(
                "/".join("[^/]+" if s is None else re.escape(s) for s in operation.segments)
            ),
            operation,
        )
        for operation in operations
    ]
    return Contract(document, operations, _prefix(operations), patterns)


def _prefix(operations: list[Operation]) -> str:
    """Leading literal segments shared by every operation path (`/api/`), else `/`."""
    common: list[str] | None = None
    for operation in operations:
        segments = operation.segments[1:]  # the path starts with `/`
        literal: list[str] = []
        for segment in segments:
            if segment is None:
                break
            literal.append(segment)
        if len(literal) == len(segments):
            literal = literal[:-1]  # a fully literal path: its last segment names the route
        if common is None:
            common = literal
        else:
            size = 0
            while size < min(len(common), len(literal)) and common[size] == literal[size]:
                size += 1
            common = common[:size]
    return "/" + "".join(f"{s}/" for s in common or [])


def check_exchange(contract: Contract, exchange: Exchange) -> list[str]:
    """R030 messages for one exchange of the application's origin (empty when it conforms).

    Requirements: AYI-FUN-340
    """
    operation = contract.operation(exchange.method, exchange.path)
    if operation is None:
        if contract.prefix == "/" or not exchange.path.startswith(contract.prefix):
            return []  # not a request to the API (page, script, image…)
        return [f"{exchange.method} {exchange.path}: no operation of the contract"]
    where = f"`{operation.operation_id}` ({operation.key})"
    spec = contract.document["paths"][operation.path][operation.method.lower()]
    found: list[str] = []
    request_schema = _json_schema(spec.get("requestBody", {}))
    if request_schema is not None and _is_json(exchange.request_type, exchange.request_body):
        found += [
            f"{where} request body {pointer}: {message}"
            for pointer, message in validate(
                request_schema, _load(exchange.request_body), contract.document
            )
        ]
    responses: dict[str, Any] = spec.get("responses", {})
    response = responses.get(str(exchange.status), responses.get("default"))
    if response is None:
        documented = ", ".join(sorted(responses))
        return [*found, f"{where} response status {exchange.status} not documented ({documented})"]
    response_schema = _json_schema(response)
    if response_schema is not None and _is_json(exchange.response_type, exchange.response_body):
        found += [
            f"{where} response {exchange.status} {pointer}: {message}"
            for pointer, message in validate(
                response_schema, _load(exchange.response_body), contract.document
            )
        ]
    return found


def _json_schema(part: dict[str, Any]) -> Any:
    content = part.get("content", {})
    media = next((m for t, m in content.items() if t.split(";")[0].strip().endswith("json")), None)
    return None if media is None else media.get("schema")


def _is_json(content_type: str, body: bytes | None) -> bool:
    return bool(body) and content_type.split(";")[0].strip().endswith("json")


def _load(body: bytes | None) -> Any:
    try:
        return json.loads(body or b"")
    except ValueError:
        return _NotJson()


class _NotJson:
    """A body announced as JSON that does not parse."""


def validate(
    schema: Any, value: Any, document: dict[str, Any], path: str = "$"
) -> list[tuple[str, str]]:
    """(JSON path, message) for every place where `value` does not match `schema`.

    Requirements: AYI-FUN-340
    """
    if isinstance(value, _NotJson):
        return [(path, "body is not valid JSON")]
    if not isinstance(schema, dict):
        return []
    if "$ref" in schema:
        return validate(_resolve(schema["$ref"], document), value, document, path)
    if value is None and schema.get("nullable") is True:
        return []
    for keyword in ("anyOf", "oneOf"):
        if keyword in schema:
            matching = [s for s in schema[keyword] if not validate(s, value, document, path)]
            if not matching:
                return [(path, f"{_describe(value)} matches none of the allowed schemas")]
            if keyword == "oneOf" and len(matching) > 1:
                return [(path, f"{_describe(value)} matches several `oneOf` schemas")]
    found: list[tuple[str, str]] = []
    for part in schema.get("allOf", []):
        found += validate(part, value, document, path)
    expected = schema.get("type")
    if expected is not None:
        names = expected if isinstance(expected, list) else [expected]
        if not any(_has_type(value, name) for name in names):
            return [*found, (path, f"expected {' or '.join(names)}, got {_describe(value)}")]
    if "enum" in schema and value not in schema["enum"]:
        found.append((path, f"{json.dumps(value)} is not one of {json.dumps(schema['enum'])}"))
    if "const" in schema and value != schema["const"]:
        found.append((path, f"{json.dumps(value)} is not {json.dumps(schema['const'])}"))
    if isinstance(value, dict):
        found += _object(schema, value, document, path)
    if isinstance(value, list) and "items" in schema:
        for index, item in enumerate(value):
            found += validate(schema["items"], item, document, f"{path}[{index}]")
    return found


def _object(
    schema: dict[str, Any], value: dict[str, Any], document: dict[str, Any], path: str
) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    properties: dict[str, Any] = schema.get("properties", {})
    found += [
        (f"{path}.{name}", "required field missing")
        for name in schema.get("required", [])
        if name not in value
    ]
    extra = schema.get("additionalProperties", True)
    for name, item in value.items():
        if name in properties:
            found += validate(properties[name], item, document, f"{path}.{name}")
        elif extra is False:
            found.append((f"{path}.{name}", "field not in the contract"))
        elif isinstance(extra, dict):
            found += validate(extra, item, document, f"{path}.{name}")
    return found


def _resolve(ref: str, document: dict[str, Any]) -> Any:
    if not ref.startswith("#/"):
        return {}
    node: Any = document
    for part in ref[2:].split("/"):
        node = (
            node.get(part.replace("~1", "/").replace("~0", "~"), {})
            if isinstance(node, dict)
            else {}
        )
    return node


def _has_type(value: Any, name: str) -> bool:
    if isinstance(value, bool) and name in ("number", "integer"):
        return False
    if name == "integer" and isinstance(value, float):
        return value.is_integer()
    return isinstance(value, _TYPES.get(name, (object,)))


def _describe(value: Any) -> str:
    for name in ("null", "boolean", "integer", "number", "string", "array", "object"):
        if _has_type(value, name):
            return name
    return type(value).__name__
