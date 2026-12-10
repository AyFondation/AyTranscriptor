"""
version: 1
path: tools/ay-integrity/src/ayintegrity/commands/contracts.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-410, AYI-FUN-420, AYI-FUN-430
Description: `ayintegrity contracts` — OpenAPI from the configured application (`openapi_app`)
             or the project's own document (`openapi_file` alone), then the JavaScript
             contracts module; files rewritten only on change. `--check` writes nothing and
             reports each stale file as R011 at its first difference.
"""

from dataclasses import dataclass, field

from ayintegrity.contracts.freshness import first_difference
from ayintegrity.contracts.js import render_contracts_js
from ayintegrity.contracts.openapi import (
    OpenAPIError,
    format_document,
    load_application,
    read_document,
    write_routes,
)
from ayintegrity.core.config import Config
from ayintegrity.core.findings import Finding
from ayintegrity.core.rules import finding


@dataclass
class ContractsResult:
    """Files written or unchanged, and R011 findings in check mode.

    Requirements: AYI-FUN-430
    """

    written: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)


def contracts_configured(config: Config) -> bool:
    """An application or a document is configured (contracts are then checked).

    Requirements: AYI-FUN-430
    """
    return bool(config.contracts["openapi_app"] or config.contracts["openapi_file"])


def run_contracts(config: Config, *, check: bool = False) -> ContractsResult:
    """Generate (or check) the contracts. Raises OpenAPIError on a configuration or load error.

    Requirements: AYI-FUN-410, AYI-FUN-420, AYI-FUN-430
    """
    app, openapi_file = config.contracts["openapi_app"], config.contracts["openapi_file"]
    js_file = config.contracts["js_contracts"]
    if not openapi_file:
        raise OpenAPIError("tool.ayintegrity.contracts.openapi_file: required for contracts")
    files: dict[str, str] = {}
    if app:
        document, routes = load_application(config.root, str(app))
        write_routes(config.root, routes)
        files[str(openapi_file)] = format_document(document)
    else:
        document = read_document(config.root / str(openapi_file))
    if js_file:
        files[str(js_file)] = render_contracts_js(document, str(openapi_file))
    result = ContractsResult()
    for rel, fresh in files.items():
        path = config.root / rel
        current = path.read_text(encoding="utf-8") if path.is_file() else None
        difference = first_difference(current, fresh)
        if difference is None:
            result.unchanged.append(rel)
        elif check:
            line, text = difference
            result.findings.append(
                finding(
                    "R011",
                    rel,
                    line,
                    f"differs from a fresh generation: {text} (run `ayintegrity contracts`)",
                )
            )
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(fresh, encoding="utf-8")
            result.written.append(rel)
    return result
