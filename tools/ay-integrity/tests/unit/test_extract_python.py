"""
version: 2
path: tools/ay-integrity/tests/unit/test_extract_python.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-210, AYI-FUN-220, AYI-FUN-240, AYI-TEC-130
Description: static Python extraction — docstring references with qualified names, public /
             private units, pytest markers merged per test, no execution of the source.
"""

from pathlib import Path

import pytest

from ayintegrity.extractors.base import ExtractOptions
from ayintegrity.extractors.fastapi import FastAPIExtractor
from ayintegrity.extractors.js_esm import JsEsmExtractor
from ayintegrity.extractors.pydantic import PydanticExtractor
from ayintegrity.extractors.python import (
    ParseError,
    PythonExtractor,
    code_units,
    collect_tests,
    parse,
)

SOURCE = '''"""Module.

Requirements: XX-FUN-100
"""
import functools


def public(x):
    """Do it.

    Requirements: XX-FUN-110, XX-TEC-100
    """
    def nested():
        return x
    return nested


async def fetch():
    """No reference."""


def _private():
    """Requirements: XX-FUN-110"""


class Service:
    """Requirements: XX-TEC-100"""

    @functools.cache
    def method(self):
        """Requirements: XX-FUN-110"""

    def plain(self):
        pass

    def __init__(self):
        pass

    class Inner:
        def deep(self):
            pass


class _Hidden:
    def visible_name(self):
        pass
'''


def _units() -> dict[str, tuple[str, int, bool, list[str], list[str]]]:
    units = code_units(parse(SOURCE, "src/m.py"), "src/m.py", "Requirements:")
    return {u.qualname: (u.kind, u.line, u.public, u.refs, u.inherited) for u in units}


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.1")
def test_docstring_references_attach_to_qualified_names() -> None:
    units = _units()
    assert units["<module>"][3] == ["XX-FUN-100"]
    assert units["public"] == ("function", 8, True, ["XX-FUN-110", "XX-TEC-100"], [])
    assert units["Service"][3] == ["XX-TEC-100"]
    assert units["Service.method"] == ("method", 29, True, ["XX-FUN-110"], ["XX-TEC-100"])
    assert "public.nested" not in units and "nested" not in units


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-240.1", "AYI-FUN-240.2")
def test_public_and_private_units() -> None:
    units = _units()
    assert units["fetch"][2] is True and units["fetch"][3] == []
    assert units["_private"][2] is False and units["_private"][3] == ["XX-FUN-110"]
    assert units["Service.plain"][2:] == (True, [], ["XX-TEC-100"])
    assert units["Service.__init__"][2] is False
    assert units["Service.Inner"][2:] == (True, [], ["XX-TEC-100"])
    assert units["Service.Inner.deep"][2:] == (True, [], ["XX-TEC-100"])
    assert units["_Hidden.visible_name"][2] is False


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.1")
def test_syntax_error_is_a_parse_error() -> None:
    with pytest.raises(ParseError, match=r"src/bad\.py:1"):
        parse("def broken(:\n", "src/bad.py")


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-130.1")
def test_extraction_never_executes_the_source(tmp_path: Path) -> None:
    witness = tmp_path / "side-effect.txt"
    source = (
        f"from pathlib import Path\nPath({str(witness)!r}).write_text('ran')\n"
        "def f():\n    '''Requirements: XX-FUN-100'''\n"
    )
    units = code_units(parse(source, "m.py"), "m.py", "Requirements:")
    assert [u.qualname for u in units] == ["<module>", "f"]
    sources = {"m.py": source, "ui/app.js": "fetch('/x');\nexport function g() {}\n"}
    python_found = PythonExtractor().extract(sources, ExtractOptions())  # graph included
    js_found = JsEsmExtractor().extract({"ui/app.js": sources["ui/app.js"]}, ExtractOptions())
    assert [n.id for n in python_found.nodes if n.kind == "function"] == ["function:m.f"]
    assert [n.id for n in js_found.nodes if n.kind == "function"] == ["function:ui/app.js::g"]
    models = PydanticExtractor().extract({"m.py": source}, ExtractOptions())
    routes = FastAPIExtractor().extract({"m.py": source}, ExtractOptions(root=str(tmp_path)))
    assert (models.nodes, routes.nodes) == ([], [])
    assert not witness.exists()


TESTS = """import pytest
from pytest import mark

pytestmark = [pytest.mark.integration, pytest.mark.req("XX-FUN-100.1")]


@pytest.mark.req("XX-FUN-110.1", "XX-FUN-110.2")
@pytest.mark.parametrize("x", [1, 2])
def test_module_level(x):
    pass


@mark.unit
class TestGroup:
    pytestmark = pytest.mark.req("XX-TEC-100.1")

    @pytest.mark.req("XX-FUN-110.2")
    def test_in_class(self):
        pass

    def helper(self):
        pass


CRITERION = "XX-FUN-110.1"


@pytest.mark.req(CRITERION)
async def test_dynamic():
    pass


def helper():
    pass


class Other:
    def test_not_collected(self):
        pass
"""


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-220.1")
def test_markers_merged_from_module_class_and_function() -> None:
    cases, _unreadable = collect_tests(parse(TESTS, "tests/t.py"), "tests/t.py", "req")
    view = {c.nodeid: (c.line, c.levels, c.criteria) for c in cases}
    assert view == {
        "tests/t.py::test_module_level": (
            7, ["integration"], ["XX-FUN-100.1", "XX-FUN-110.1", "XX-FUN-110.2"],
        ),
        "tests/t.py::TestGroup::test_in_class": (
            17, ["integration", "unit"], ["XX-FUN-100.1", "XX-TEC-100.1", "XX-FUN-110.2"],
        ),
        "tests/t.py::test_dynamic": (28, ["integration"], ["XX-FUN-100.1"]),
    }  # fmt: skip


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-220.2")
def test_non_literal_marker_argument_is_reported() -> None:
    _cases, unreadable = collect_tests(parse(TESTS, "tests/t.py"), "tests/t.py", "req")
    assert unreadable == [28]
