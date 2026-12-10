"""
version: 3
path: tools/ay-integrity/tests/unit/test_references.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-210, AYI-FUN-220, AYI-FUN-240, AYI-FUN-280
Description: id lists, header field in every comment syntax, code / test id validation,
             exclusion globs, file walking.
"""

from pathlib import Path

import pytest
from tests.helpers import write

from ayintegrity.core.config import HEADER_FILES, Config
from ayintegrity.core.references import (
    check_ids,
    file_kind,
    header_references,
    is_excluded,
    walk_files,
)
from ayintegrity.core.requirements import load_requirements
from ayintegrity.extractors.base import split_ids


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.4")
@pytest.mark.parametrize(
    "text", ["XX-FUN-100, XX-TEC-100", "XX-FUN-100 XX-TEC-100", " XX-FUN-100 ,  XX-TEC-100 , "]
)
def test_id_lists_accept_commas_and_spaces(text: str) -> None:
    assert split_ids(text) == ["XX-FUN-100", "XX-TEC-100"]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.3")
@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("a.py", '"""\nversion: 1\npath: a.py\nrequirements: XX-FUN-100, XX-TEC-100\n"""\n'),
        ("a.py", "#!/usr/bin/env python3\n# requirements: XX-FUN-100 XX-TEC-100\n"),
        ("a.js", "// version: 1\n// requirements: XX-FUN-100, XX-TEC-100\n"),
        ("a.js", "/**\n * version: 1\n * requirements: XX-FUN-100, XX-TEC-100\n */\n"),
        ("a.css", "/* requirements: XX-FUN-100, XX-TEC-100 */\nbody {}\n"),
        ("a.html", "<!-- version: 1 | requirements: XX-FUN-100, XX-TEC-100 | x: y -->\n"),
        ("a.md", "<!-- version: 1 | path: a.md | requirements: XX-FUN-100, XX-TEC-100 -->\n"),
        ("a.yaml", "# version: 1\n# requirements: XX-FUN-100, XX-TEC-100\nkey: 1\n"),
        ("a.toml", "# requirements: XX-FUN-100, XX-TEC-100\n[x]\n"),
        ("Dockerfile", "# syntax=docker/dockerfile:1\n# requirements: XX-FUN-100, XX-TEC-100\n"),
    ],
)
def test_header_field_in_every_comment_syntax(name: str, text: str) -> None:
    assert file_kind(name) is not None
    ids, line = header_references(text, "requirements:")
    assert ids == ["XX-FUN-100", "XX-TEC-100"]
    assert text.splitlines()[line - 1].count("XX-FUN-100") == 1


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.3")
def test_header_field_only_in_the_header_zone_and_case_sensitive() -> None:
    late = "\n" * 50 + "# requirements: XX-FUN-100\n"
    assert header_references(late, "requirements:") == ([], 0)
    assert header_references('"""\nRequirements: XX-FUN-100\n"""', "requirements:") == ([], 0)
    assert file_kind("data.json") is None
    assert file_kind("Dockerfile.gpu") == "hash"


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.3")
@pytest.mark.parametrize(
    "text",
    [
        '"""\nrequirements: XX-FUN-100,\n              XX-TEC-100\nDescription: x\n"""\n',
        "# requirements: XX-FUN-100,\n#   XX-TEC-100\n# Description: x\n",
        "/**\n * requirements: XX-FUN-100,\n *   XX-TEC-100\n */\n",
        "<!-- requirements: XX-FUN-100,\n     XX-TEC-100 -->\n",
    ],
)
def test_header_list_ending_with_a_comma_continues(text: str) -> None:
    assert header_references(text, "requirements:") == (
        ["XX-FUN-100", "XX-TEC-100"],
        2 - text.startswith(("#", "<")),
    )


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.3")
def test_header_continuation_stops_at_the_next_field() -> None:
    text = '"""\nrequirements: XX-FUN-100,\nDescription: XX-TEC-100\n"""\n'
    assert header_references(text, "requirements:") == (["XX-FUN-100"], 2)


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.4")
@pytest.mark.parametrize(
    ("ids", "message"),
    [
        (["XX-FUN-100"], None),
        (["XX-FUN-990"], "unknown reference XX-FUN-990"),
        (["XX-FUN-1O0"], "invalid reference 'XX-FUN-1O0'"),
        (["YY-FUN-100"], "invalid reference 'YY-FUN-100'"),
        (["XX-FUN-100.1"], "XX-FUN-100.1 is a criterion: reference the requirement"),
    ],
)
def test_code_ids_are_validated(config: Config, ids: list[str], message: str | None) -> None:
    reqset = load_requirements(config)[0]
    findings = check_ids(ids, "src/a.py", 4, reqset, config, criteria_expected=False)
    assert [(f.code, f.line, f.message) for f in findings] == (
        [("T001", 4, message)] if message else []
    )


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-220.2")
@pytest.mark.parametrize(
    ("ids", "code", "message"),
    [
        (["XX-FUN-110.2"], None, None),
        (["XX-FUN-110"], "T001", "XX-FUN-110 is a requirement: name its criteria (XX-FUN-110.n)"),
        (["XX-FUN-110.9"], "T001", "unknown reference XX-FUN-110.9"),
        (["XX-FUN-120.1"], "T001", "unknown reference XX-FUN-120.1"),
        (["oops"], "T001", "invalid reference 'oops'"),
    ],
)
def test_test_ids_must_name_existing_criteria(
    config: Config, ids: list[str], code: str | None, message: str | None
) -> None:
    reqset = load_requirements(config)[0]
    findings = check_ids(ids, "tests/t.py", 7, reqset, config, criteria_expected=True)
    assert [(f.code, f.message) for f in findings] == ([(code, message)] if code else [])


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-240.3")
@pytest.mark.parametrize(
    ("rel", "patterns", "excluded"),
    [
        ("src/__init__.py", ["**/__init__.py"], True),
        ("__init__.py", ["**/__init__.py"], True),
        ("src/pkg/__init__.py", ["**/__init__.py"], True),
        ("src/pkg/init.py", ["**/__init__.py"], False),
        ("app/ui/js/contracts.js", ["app/ui/js/contracts.js"], True),
        ("app/ui/js/gen/a.js", ["app/*/js/gen/*.js"], True),
        ("app/ui/js/gen/sub/a.js", ["app/*/js/gen/*.js"], False),
        ("app/x.py", ["app/?.py"], True),
        ("app/x.py", [], False),
    ],
)
def test_exclusion_globs(rel: str, patterns: list[str], excluded: bool) -> None:
    assert is_excluded(rel, patterns) is excluded


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-240.1")
def test_walk_skips_caches_and_hidden_directories(project: Path, config: Config) -> None:
    write(project, "src/__pycache__/demo.cpython-313.pyc", "x")
    write(project, "src/.hidden/a.py", "x")
    write(project, "src/node_modules/lib/a.js", "x")
    assert walk_files(config, ["src", "missing", "pyproject.toml"]) == [
        "pyproject.toml",
        "src/demo.py",
        "src/ui/app.js",
        "src/ui/index.html",
    ]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-280.1")
@pytest.mark.parametrize(
    "name",
    ["Makefile", ".gitignore", ".dockerignore", ".gitattributes", ".editorconfig", ".env.example"],
)
def test_named_files_without_a_suffix_carry_a_header(name: str) -> None:
    names = HEADER_FILES
    assert file_kind(name) is None  # unknown without the list of names
    assert file_kind(name, names) == "hash"
    assert file_kind(f"{name}.bak", names) is None
    text = "# version: 1\n# requirements: XX-TEC-100,\n#   XX-FUN-100\n**\n!app/\n"
    assert header_references(text, "requirements:") == (["XX-TEC-100", "XX-FUN-100"], 2)
