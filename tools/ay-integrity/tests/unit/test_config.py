"""
version: 4
path: tools/ay-integrity/tests/unit/test_config.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-200, AYI-TEC-210, AYI-TEC-220
Description: configuration discovery, validation, defaults (compared with
             docs/configuration.md) and rule catalogue (compared with docs/rules.md).
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from ayintegrity.core.config import ConfigError, find_pyproject, load_config, parse_config
from ayintegrity.core.findings import Severity
from ayintegrity.core.rules import RULES, finding
from ayintegrity.resources import asset_dir


def _doc(name: str) -> str:
    return asset_dir("docs").joinpath(name).read_text(encoding="utf-8")


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-200.1")
def test_pyproject_found_from_a_subdirectory_and_paths_relative_to_it(project: Path) -> None:
    nested = project / "requirements" / "functional"
    assert find_pyproject(nested) == (project / "pyproject.toml").resolve()
    config = load_config(nested)
    assert config.root == project.resolve()
    assert config.requirements_dir == project.resolve() / "requirements"


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-200.1")
def test_pyproject_without_section_is_skipped_until_none_left(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match=r"no pyproject\.toml"):
        find_pyproject(tmp_path)


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-210.1")
def test_invalid_toml_is_a_configuration_error(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[tool.ayintegrity]\nprefix = 'X'\n[tool.ayintegrity]\n", encoding="utf-8"
    )
    with pytest.raises(ConfigError):
        load_config(tmp_path)


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-210.1")
@pytest.mark.parametrize(
    ("raw", "key"),
    [
        ({}, "tool.ayintegrity.prefix"),
        ({"prefix": ""}, "tool.ayintegrity.prefix"),
        ({"prefix": "X", "bogus": 1}, "tool.ayintegrity.bogus"),
        ({"prefix": "X", "trace": {"typo": 1}}, "tool.ayintegrity.trace.typo"),
        ({"prefix": "X", "trace": {"types": "FUN"}}, "tool.ayintegrity.trace.types"),
        ({"prefix": "X", "trace": {"types": [1]}}, "tool.ayintegrity.trace.types"),
        ({"prefix": "X", "trace": {"matrix": 3}}, "tool.ayintegrity.trace.matrix"),
        ({"prefix": "X", "trace": []}, "tool.ayintegrity.trace"),
        (
            {"prefix": "X", "components": {"ui": {"coverage_min": True}}},
            "tool.ayintegrity.components.ui.coverage_min",
        ),
        (
            {"prefix": "X", "components": {"ui": {"coverage_min": "85"}}},
            "tool.ayintegrity.components.ui.coverage_min",
        ),
        ({"prefix": "X", "layers": {"app": "api"}}, "tool.ayintegrity.layers.app"),
        ({"prefix": "X", "mutation": {"blocking": "no"}}, "tool.ayintegrity.mutation.blocking"),
    ],
)
def test_invalid_configuration_names_the_faulty_key(raw: dict[str, Any], key: str) -> None:
    with pytest.raises(ConfigError, match=re.escape(key)):
        parse_config(raw, Path("."))


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-210.2")
def test_defaults_match_documented_table() -> None:
    config = parse_config({"prefix": "X", "components": {"c": {}}}, Path("."))
    sections = {
        "trace": config.trace,
        "contracts": config.contracts,
        "components": config.components["c"],
        "graph": config.graph,
        "mutation": config.mutation,
    }
    rows = re.findall(r"^\| `([a-z_.*]+)` \| `?([^|`]+?)`? \|", _doc("configuration.md"), re.M)
    checked = 0
    for key, documented in rows:
        if key == "prefix":
            continue
        section, name = key.split(".")[0], key.split(".")[-1]
        expected = None if documented == "—" else json.loads(documented)  # — : no default
        assert sections[section][name] == expected, key
        checked += 1
    assert checked >= 6


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-210.2")
def test_documented_example_is_a_valid_configuration() -> None:
    import tomllib

    block = re.search(r"```toml\n(.*?)```", _doc("configuration.md"), re.S)
    assert block is not None
    raw = tomllib.loads(block.group(1))["tool"]["ayintegrity"]
    config = parse_config(raw, Path("."))
    assert config.rules == {"T031": "error"}
    assert config.components["ui"]["typecheck_js"] is True


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-220.1")
def test_rule_defaults_match_catalogue() -> None:
    rows = re.findall(r"^\| `([RT]\d{3})` \| (error|warning) \|", _doc("rules.md"), re.M)
    assert {code: Severity(level) for code, level in rows} == {
        code: severity for code, (severity, _title) in RULES.items()
    }
    assert finding("T002", "p", 1, "m").severity is Severity.WARNING


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-220.2")
def test_unknown_rule_code_or_level_is_a_configuration_error() -> None:
    with pytest.raises(ConfigError, match=r"rules\.T999: unknown rule code"):
        parse_config({"prefix": "X", "rules": {"T999": "off"}}, Path("."))
    with pytest.raises(ConfigError, match=r"rules\.T031: expected one of"):
        parse_config({"prefix": "X", "rules": {"T031": "fatal"}}, Path("."))
    assert parse_config({"prefix": "X", "rules": {"T031": "off"}}, Path(".")).rules == {
        "T031": "off"
    }


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-210.1", "AYI-TEC-210.2")
def test_enforce_priorities_default_and_validation() -> None:
    assert parse_config({"prefix": "X"}, Path(".")).enforce_priorities == ["must", "should"]
    custom = {"prefix": "X", "trace": {"enforce_priorities": ["must"]}}
    assert parse_config(custom, Path(".")).enforce_priorities == ["must"]
    with pytest.raises(ConfigError, match="enforce_priorities: unknown priority 'urgent'"):
        parse_config({"prefix": "X", "trace": {"enforce_priorities": ["urgent"]}}, Path("."))
