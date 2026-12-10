"""
version: 1
path: tools/ay-integrity/src/ayintegrity/extractors/fastapi.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-520, AYI-TEC-120, AYI-TEC-130
Description: the `fastapi` extractor: `http_route` nodes (method, path, operationId) with `handles`
             (route → handler function), `reads` (request models) and `returns` (response
             models) edges. It reads the routes recorded by `ayintegrity contracts` (the only
             run of the application); without them, routes come from the committed OpenAPI
             document, without handlers.
"""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ayintegrity.extractors.base import Edge, Extraction, ExtractOptions, Node, node_id

ROUTES_FILE = ".ayintegrity/routes.json"
METHODS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")


class FastAPIExtractor:
    """Routes of the application and their handlers and models.

    Requirements: AYI-FUN-520, AYI-TEC-120
    """

    name = "fastapi"
    suffixes: tuple[str, ...] = (".py",)

    def extract(self, sources: Mapping[str, str], options: ExtractOptions) -> Extraction:
        """Route nodes and edges from the recorded routes (or the OpenAPI document).

        Requirements: AYI-FUN-520, AYI-TEC-130
        """
        result = Extraction()
        root = Path(options.root)
        routes = _recorded(root / ROUTES_FILE)
        if routes is None and options.openapi_file:
            routes = _from_openapi(root / options.openapi_file)
            if routes:
                result.errors.append(
                    (
                        options.openapi_file,
                        1,
                        "route handlers unknown: run `ayintegrity contracts` to record them",
                    )
                )
        for route in routes or []:
            route_id = node_id("http_route", f"{route['method']} {route['path']}")
            attrs = {
                "method": route["method"],
                "path": route["path"],
                "operation_id": route["operation_id"],
            }
            result.nodes.append(
                Node(route_id, "http_route", f"{route['method']} {route['path']}", attrs=attrs)
            )
            if route.get("handler"):
                result.edges.append(
                    Edge(route_id, node_id("function", route["handler"]), "handles")
                )
            result.edges += [
                Edge(route_id, node_id("model", m), "reads")
                for m in route.get("request_models", [])
            ]
            result.edges += [
                Edge(route_id, node_id("model", m), "returns")
                for m in route.get("response_models", [])
            ]
        return result


def _recorded(path: Path) -> list[dict[str, Any]] | None:
    if not path.is_file():
        return None
    data: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _from_openapi(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    document = json.loads(path.read_text(encoding="utf-8"))
    return [
        {"method": method.upper(), "path": route_path, "operation_id": op.get("operationId", "")}
        for route_path, item in sorted(document.get("paths", {}).items())
        for method in METHODS
        if isinstance(op := item.get(method), dict)
    ]
