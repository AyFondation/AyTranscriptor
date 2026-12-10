"""
version: 1
path: tools/ay-integrity/src/ayintegrity/extractors/operations.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-440, AYI-FUN-530
Description: the operations of the committed OpenAPI document, as the UI checks need them:
             method, path template, path and query parameters, request body (and whether it
             is required), keyed by `operationId`. Operations without `operationId` are skipped
             (a client function is named after it).
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

METHODS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")
_PARAM = re.compile(r"^\{(?P<name>[^}]+)\}$")


@dataclass(frozen=True)
class Operation:
    """One API operation of the contract.

    Requirements: AYI-FUN-440
    """

    operation_id: str
    method: str  # upper case
    path: str
    query: tuple[str, ...] = ()
    body: bool = False
    body_required: bool = False

    @property
    def key(self) -> str:
        """`METHOD /path` (allow-list entries and route node names use it).

        Requirements: AYI-FUN-440
        """
        return f"{self.method} {self.path}"

    @property
    def segments(self) -> list[str | None]:
        """Path segments; `None` for a `{parameter}` segment.

        Requirements: AYI-FUN-440
        """
        return [None if _PARAM.match(s) else s for s in self.path.split("/")]

    @property
    def path_params(self) -> list[str]:
        """Names of the path parameters, in path order.

        Requirements: AYI-FUN-440
        """
        return [m["name"] for s in self.path.split("/") if (m := _PARAM.match(s))]


def read_operations(path: Path) -> dict[str, Operation]:
    """Operations of an OpenAPI document by `operationId` (empty when the file is missing).

    Requirements: AYI-FUN-440, AYI-FUN-530
    """
    if not path.is_file():
        return {}
    document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    result: dict[str, Operation] = {}
    for route, item in sorted(document.get("paths", {}).items()):
        shared = item.get("parameters", [])
        for method in METHODS:
            op = item.get(method)
            if not isinstance(op, dict) or not op.get("operationId"):
                continue
            params = [*shared, *op.get("parameters", [])]
            body = op.get("requestBody")
            result[str(op["operationId"])] = Operation(
                str(op["operationId"]),
                method.upper(),
                route,
                tuple(p["name"] for p in params if p.get("in") == "query"),
                isinstance(body, dict),
                isinstance(body, dict) and bool(body.get("required")),
            )
    return result
