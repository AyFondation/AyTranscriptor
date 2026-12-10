"""
version: 2
path: tests/test_licence.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-800
Description: the application is free software under the GNU GPL version 3 or later — licence
             text at the repository root, SPDX expression in the package definition.
"""

import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
GPL3_MARKS = [
    "GNU GENERAL PUBLIC LICENSE",
    "Version 3, 29 June 2007",
    "TERMS AND CONDITIONS",
    "END OF TERMS AND CONDITIONS",
    "How to Apply These Terms to Your New Programs",
]


@pytest.mark.unit
@pytest.mark.static
@pytest.mark.req("TR-TEC-800.1")
def test_the_application_is_licensed_under_gpl3_or_later() -> None:
    licence = ROOT / "LICENSE"
    assert licence.is_file(), "LICENSE missing: curl https://www.gnu.org/licenses/gpl-3.0.txt"
    text = licence.read_text(encoding="utf-8")
    first = next(line.strip() for line in text.splitlines() if line.strip())
    assert first == GPL3_MARKS[0]
    assert [m for m in GPL3_MARKS if m not in text] == []
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["license"] == "GPL-3.0-or-later"
    assert project["license-files"] == ["LICENSE"]
