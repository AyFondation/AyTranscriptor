"""
version: 4
path: tests/test_licences_compatible.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-800, TR-FUN-190
Description: every Python library of the inventory has a licence compatible with the
             application's (list kept in licences.toml); a library declaring no licence is
             reported for review (warning), not failed; an exception of licences.toml
             accepts one library at the exact version of the lock files; the system
             libraries of licences.toml (NVIDIA GPU runtime) are accepted whatever their
             licence. The synthesis engine and the voices of the example's sound are compatible
             too (TR-FUN-190.4). `refused()` also judges the inventory of a built image
             (tests/deploy/test_image.py).
"""

import re
import tomllib
import warnings
from collections.abc import Iterable
from fnmatch import fnmatch

import pytest

from app.server.config import CATALOGUE_FILE, EXAMPLE_FILE, PYPROJECT_FILE, REPO_ROOT
from app.server.models.catalogue import load_catalogue
from app.server.services.inventory import build_about, example_components, python_libraries
from tests.helpers import read_lock

pytestmark = pytest.mark.unit

with (REPO_ROOT / "licences.toml").open("rb") as f:
    LICENCES = tomllib.load(f)
COMPATIBLE = frozenset(LICENCES["compatible"])
EXCEPTIONS = {(e["name"], e["licence"]): e for e in LICENCES.get("exception", [])}
SYSTEM = LICENCES["system"]
LOCKS = sorted((REPO_ROOT / "locks").glob("*.txt"))

_TOKEN = re.compile(r"\(|\)|[^\s()]+")


def compatible(expression: str, allowed: frozenset[str]) -> bool:
    """SPDX expression: OR needs one compatible side, AND both; `X WITH exception` counts as
    X (exceptions only add permissions); parentheses group."""
    tokens = _TOKEN.findall(expression)
    position = 0
    broken = False  # malformed: never compatible

    def either() -> bool:
        nonlocal position
        result = both()
        while position < len(tokens) and tokens[position] == "OR":
            position += 1
            result = both() or result  # always parse the right side
        return result

    def both() -> bool:
        nonlocal position
        result = single()
        while position < len(tokens) and tokens[position] == "AND":
            position += 1
            result = single() and result
        return result

    def single() -> bool:
        nonlocal position, broken
        if position >= len(tokens):
            broken = True  # an operator with nothing after it
            return False
        item = tokens[position]
        position += 1
        if item == "(":
            result = either()
            position += 1  # ")"
        else:
            result = item in allowed
        if position < len(tokens) and tokens[position] == "WITH":
            position += 2
        return result

    ok = either()
    return ok and not broken and position == len(tokens)


@pytest.mark.req("TR-TEC-800.3")
@pytest.mark.static  # checks the judge of this file, runs no product code
@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("MIT", True),
        ("GPL-2.0-only", False),
        ("Apache-2.0 OR GPL-2.0-only", True),
        ("Apache-2.0 AND GPL-2.0-only", False),
        ("BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0", True),
        ("(MIT OR GPL-2.0-only) AND Apache-2.0", True),
        ("GPL-3.0-or-later WITH GCC-exception-3.1", True),
        ("MIT OR", False),
    ],
)
def test_licence_expressions_are_judged(expression: str, expected: bool) -> None:
    assert compatible(expression, COMPATIBLE) is expected


def refused(libraries: Iterable[tuple[str, str, str]]) -> list[str]:
    """The libraries (name, version, licence) that licences.toml does not accept: licence
    declared, outside the compatible list, neither an exception nor a system library."""
    return sorted(
        f"{name} {version}: {licence}"
        for name, version, licence in libraries
        if licence != "unknown"
        and not compatible(licence, COMPATIBLE)
        and (name, licence) not in EXCEPTIONS
        and not any(fnmatch(name, pattern) for pattern in SYSTEM["packages"])
    )


@pytest.mark.req("TR-TEC-800.3")
@pytest.mark.static  # checks the judge of this file, runs no product code
def test_system_libraries_are_accepted_others_are_not() -> None:
    proprietary = "Other/Proprietary License"
    assert refused([("nvidia-cudnn-cu12", "9.10.2.21", proprietary)]) == []
    assert refused([("nvidia-cudnn", "9", proprietary), ("cudnn-cu12", "9", proprietary)]) == [
        f"cudnn-cu12 9: {proprietary}",
        f"nvidia-cudnn 9: {proprietary}",
    ]


@pytest.mark.req("TR-TEC-800.3")
@pytest.mark.static  # inspects licences.toml and the lock files only
def test_system_libraries_are_justified_and_shipped() -> None:
    assert SYSTEM["reason"].strip()
    locked = {name for lock in LOCKS for name in read_lock(lock).versions}
    for pattern in SYSTEM["packages"]:
        assert [n for n in locked if fnmatch(n, pattern)], f"{pattern}: matches nothing shipped"


@pytest.mark.req("TR-TEC-800.3")
def test_every_library_has_a_licence_compatible_with_gpl3() -> None:
    python_libraries.cache_clear()  # computed by this test
    about = build_about(PYPROJECT_FILE, load_catalogue(CATALOGUE_FILE), None)
    libraries = [c for c in about.components if c.kind == "library"]
    undeclared = sorted(c.name for c in libraries if c.licence == "unknown")
    if undeclared:
        warnings.warn(
            f"to review, no licence declared: {', '.join(undeclared)}", UserWarning, stacklevel=1
        )
    assert refused((c.name, c.version, c.licence) for c in libraries) == []


@pytest.mark.req("TR-FUN-190.4")
def test_the_engine_and_voices_of_the_example_have_compatible_licences() -> None:
    components = example_components(EXAMPLE_FILE)
    assert [c.name for c in components][:1] == ["Piper"] and len(components) >= 3
    for component in components:
        assert compatible(component.licence, COMPATIBLE), f"{component.name}: {component.licence}"


@pytest.mark.req("TR-TEC-800.3")
@pytest.mark.static  # inspects licences.toml and the lock files only
def test_every_exception_is_justified_needed_and_for_the_shipped_version() -> None:
    assert LOCKS
    for (name, licence), entry in EXCEPTIONS.items():
        assert entry["reason"].strip(), f"{name}: no reason"
        assert not compatible(licence, COMPATIBLE), f"{name}: exception not needed"
        for lock in LOCKS:
            shipped = read_lock(lock).versions.get(name, {entry["version"]})
            assert shipped == {entry["version"]}, f"{name} {shipped} in {lock.name}: to review"
