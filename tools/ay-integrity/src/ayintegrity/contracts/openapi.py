"""
version: 1
path: tools/ay-integrity/src/ayintegrity/contracts/openapi.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-410, AYI-FUN-520, AYI-TEC-130
Description: OpenAPI document of the configured application, produced in a subprocess of the
             project's interpreter (the only execution of project code besides the test run):
             the factory or app object is loaded from the project root, `app.openapi()` is
             serialised deterministically, and the routes (method, path, operationId, handler,
             request and response models) are recorded for the `fastapi` extractor.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from ayintegrity.extractors.fastapi import ROUTES_FILE

# Run by the project's interpreter: imports the application, never this package.
LOADER = r"""
import importlib, json, sys, typing

def models(annotation):
    found, pending = [], [annotation]
    while pending:
        current = pending.pop(0)
        if isinstance(current, type) and hasattr(current, "model_fields"):
            module = current.__module__
            if not module.startswith(("fastapi.", "pydantic.")):
                found.append(f"{module}.{current.__qualname__}")
        pending += list(typing.get_args(current))
    return sorted(set(found))

module_name, _, attr = sys.argv[1].partition(":")
target = getattr(importlib.import_module(module_name), attr)
app = target if hasattr(target, "openapi") else target()
def flatten(routes):
    for route in routes:
        if hasattr(route, "effective_route_contexts"):  # FastAPI >= 0.13x: included routers
            yield from route.effective_route_contexts()
        else:
            yield route

def annotation(field):
    if field is None:
        return None
    found = getattr(field, "type_", None)
    if found is None:
        found = getattr(getattr(field, "field_info", None), "annotation", None)
    return found

routes = []
for route in flatten(getattr(app, "routes", [])):
    endpoint = getattr(route, "endpoint", None)
    if endpoint is None or not getattr(route, "include_in_schema", False):
        continue
    body = getattr(route, "body_field", None)
    for method in sorted(getattr(route, "methods", None) or []):
        routes.append({
            "method": method,
            "path": route.path,
            "operation_id": route.operation_id or route.unique_id,
            "handler": f"{endpoint.__module__}.{endpoint.__qualname__}",
            "request_models": models(annotation(body)),
            "response_models": models(getattr(route, "response_model", None)),
        })
json.dump({"openapi": app.openapi(), "routes": routes}, sys.stdout, default=str)
"""


class OpenAPIError(Exception):
    """The application could not be loaded or the document read.

    Requirements: AYI-FUN-410
    """


def format_document(document: dict[str, Any]) -> str:
    """Keys sorted, 2-space indentation, final newline.

    Requirements: AYI-FUN-410
    """
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def load_application(root: Path, spec: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """OpenAPI document and routes of `module:attr` (factory or app), in a subprocess run
    from the project root with this interpreter.

    Requirements: AYI-FUN-410, AYI-FUN-520, AYI-TEC-130
    """
    if ":" not in spec:
        raise OpenAPIError(f"openapi_app {spec!r}: expected 'module:attribute'")
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(root), env.get("PYTHONPATH", "")]))
    result = subprocess.run(
        [sys.executable, "-c", LOADER, spec],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        last = (result.stderr.strip().splitlines() or ["no output"])[-1]
        raise OpenAPIError(f"cannot load {spec}: {last}")
    data = json.loads(result.stdout)
    return data["openapi"], data["routes"]


def read_document(path: Path) -> dict[str, Any]:
    """A committed or project-produced OpenAPI document.

    Requirements: AYI-FUN-410
    """
    try:
        document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise OpenAPIError(f"{path}: {exc}") from exc
    return document


def write_routes(root: Path, routes: list[dict[str, Any]]) -> None:
    """Record the routes for the `fastapi` extractor (not committed).

    Requirements: AYI-FUN-520
    """
    path = root / ROUTES_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(routes, indent=2, sort_keys=True) + "\n", encoding="utf-8")
