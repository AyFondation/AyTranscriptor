"""
version: 3
path: tools/ay-integrity/src/ayintegrity/core/config.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-200, AYI-TEC-210, AYI-TEC-220, AYI-TEC-230, AYI-TEC-120, AYI-FUN-550,
  AYI-FUN-280
Description: `[tool.ayintegrity]` from the project's pyproject.toml — discovery, typed defaults
             (as documented in docs/configuration.md), validation naming the faulty key.
"""

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ayintegrity.core.rules import RULES
from ayintegrity.extractors.registry import available

SEVERITY_LEVELS = ("error", "warning", "off")
PRIORITIES = ("must", "should", "could")
GRAPH_FORMATS = ("mermaid", "json", "svg")


class ConfigError(Exception):
    """Invalid or missing configuration (CLI exit code 2).

    Requirements: AYI-TEC-210
    """


# Files without a suffix whose `#` header carries references (AYI-FUN-280).
HEADER_FILES = [
    "Makefile",
    ".gitignore",
    ".dockerignore",
    ".gitattributes",
    ".editorconfig",
    ".env.example",
]

# Section schemas: key -> (expected type, default). `list` means list of str.
_TRACE: dict[str, tuple[type, Any]] = {
    "requirements_dir": (str, "requirements"),
    "types": (list, ["FUN", "TEC"]),
    "matrix": (str, "requirements/TRACEABILITY.md"),
    "code_paths": (list, []),
    "test_paths": (list, ["tests"]),
    "code_keyword": (str, "Requirements:"),
    "js_tag": (str, "@requirements"),
    "header_field": (str, "requirements:"),
    "test_marker": (str, "req"),
    "enforce_priorities": (list, ["must", "should"]),
    "exclude": (list, []),
    "header_files": (list, HEADER_FILES),
}
_CONTRACTS: dict[str, tuple[type, Any]] = {
    "openapi_app": (str, None),
    "openapi_file": (str, None),
    "js_contracts": (str, None),
    "api_client": (str, None),
    "allow_unused_operations": (list, []),
}
_COMPONENT: dict[str, tuple[type, Any]] = {
    "extractors": (list, []),
    "paths": (list, []),
    "coverage_min": (int, 85),
    "typecheck_js": (bool, False),
}
_GRAPH: dict[str, tuple[type, Any]] = {
    "output_dir": (str, "docs/graph"),
    "formats": (list, ["mermaid", "json"]),
}
_MUTATION: dict[str, tuple[type, Any]] = {
    "paths": (list, []),
    "blocking": (bool, False),
}
_TOP_LEVEL = {"prefix", "trace", "contracts", "components", "layers", "graph", "mutation", "rules"}


@dataclass(frozen=True)
class Config:
    """Validated configuration of one project.

    Requirements: AYI-TEC-200
    """

    root: Path
    prefix: str
    trace: dict[str, Any]
    contracts: dict[str, Any]
    components: dict[str, dict[str, Any]]
    layers: dict[str, list[str]]
    graph: dict[str, Any]
    mutation: dict[str, Any]
    rules: dict[str, str] = field(default_factory=dict)

    @property
    def requirements_dir(self) -> Path:
        """Absolute path of the requirements directory.

        Requirements: AYI-TEC-200
        """
        return self.root / str(self.trace["requirements_dir"])

    @property
    def enforce_priorities(self) -> list[str]:
        """Priorities whose approved requirements are enforced.

        Requirements: AYI-TEC-230
        """
        return list(self.trace["enforce_priorities"])


def find_pyproject(start: Path) -> Path:
    """Closest pyproject.toml declaring `[tool.ayintegrity]`, from `start` upwards.

    Requirements: AYI-TEC-200
    """
    for directory in [start.resolve(), *start.resolve().parents]:
        candidate = directory / "pyproject.toml"
        if candidate.is_file() and "ayintegrity" in _read_toml(candidate).get("tool", {}):
            return candidate
    raise ConfigError(f"no pyproject.toml with [tool.ayintegrity] found from {start}")


def load_config(start: Path) -> Config:
    """Load and validate the configuration found from `start`.

    Requirements: AYI-TEC-200, AYI-TEC-210
    """
    pyproject = find_pyproject(start)
    return parse_config(_read_toml(pyproject)["tool"]["ayintegrity"], pyproject.parent)


def _read_toml(path: Path) -> dict[str, Any]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: {exc}") from exc


def parse_config(raw: Mapping[str, Any], root: Path) -> Config:
    """Validate a raw `[tool.ayintegrity]` table and apply defaults.

    Requirements: AYI-TEC-210, AYI-TEC-220, AYI-TEC-230, AYI-TEC-120, AYI-FUN-550
    """
    _check_keys(raw, _TOP_LEVEL, "tool.ayintegrity")
    prefix = raw.get("prefix")
    if not isinstance(prefix, str) or not prefix:
        raise ConfigError("tool.ayintegrity.prefix: required, non-empty string")

    trace = _section(raw.get("trace", {}), _TRACE, "tool.ayintegrity.trace")
    unknown = sorted(set(trace["enforce_priorities"]) - set(PRIORITIES))
    if unknown:
        raise ConfigError(
            f"tool.ayintegrity.trace.enforce_priorities: unknown priority {unknown[0]!r}"
        )

    components_raw = _table(raw.get("components", {}), "tool.ayintegrity.components")
    components = {
        name: _section(value, _COMPONENT, f"tool.ayintegrity.components.{name}")
        for name, value in components_raw.items()
    }

    extractors = available()
    for name, component in components.items():
        for extractor in component["extractors"]:
            if extractor not in extractors:
                raise ConfigError(
                    f"tool.ayintegrity.components.{name}.extractors: unknown extractor "
                    f"{extractor!r} (available: {', '.join(extractors)})"
                )

    graph = _section(raw.get("graph", {}), _GRAPH, "tool.ayintegrity.graph")
    for fmt in graph["formats"]:
        if fmt not in GRAPH_FORMATS:
            raise ConfigError(
                f"tool.ayintegrity.graph.formats: unknown format {fmt!r} "
                f"(expected {', '.join(GRAPH_FORMATS)})"
            )

    layers_raw = _table(raw.get("layers", {}), "tool.ayintegrity.layers")
    layers: dict[str, list[str]] = {}
    for name, value in layers_raw.items():
        layers[name] = _typed(value, list, f"tool.ayintegrity.layers.{name}")

    rules_raw = _table(raw.get("rules", {}), "tool.ayintegrity.rules")
    rules: dict[str, str] = {}
    for code, level in rules_raw.items():
        if code not in RULES:
            raise ConfigError(f"tool.ayintegrity.rules.{code}: unknown rule code")
        if level not in SEVERITY_LEVELS:
            raise ConfigError(
                f"tool.ayintegrity.rules.{code}: expected one of {', '.join(SEVERITY_LEVELS)}"
            )
        rules[code] = level

    return Config(
        root=root,
        prefix=prefix,
        trace=trace,
        contracts=_section(raw.get("contracts", {}), _CONTRACTS, "tool.ayintegrity.contracts"),
        components=components,
        layers=layers,
        graph=graph,
        mutation=_section(raw.get("mutation", {}), _MUTATION, "tool.ayintegrity.mutation"),
        rules=rules,
    )


def _table(value: Any, key: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{key}: expected a table")
    return value


def _check_keys(table: Mapping[str, Any], allowed: set[str], key: str) -> None:
    for name in table:
        if name not in allowed:
            raise ConfigError(f"{key}.{name}: unknown key")


def _typed(value: Any, expected: type, key: str) -> Any:
    if expected is list:
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ConfigError(f"{key}: expected a list of strings")
        return list(value)
    if expected is int and isinstance(value, bool):
        raise ConfigError(f"{key}: expected int")
    if not isinstance(value, expected):
        raise ConfigError(f"{key}: expected {expected.__name__}")
    return value


def _section(raw: Any, schema: dict[str, tuple[type, Any]], key: str) -> dict[str, Any]:
    table = _table(raw, key)
    _check_keys(table, set(schema), key)
    result: dict[str, Any] = {}
    for name, (expected, default) in schema.items():
        if name in table:
            result[name] = _typed(table[name], expected, f"{key}.{name}")
        else:
            result[name] = list(default) if isinstance(default, list) else default
    return result
