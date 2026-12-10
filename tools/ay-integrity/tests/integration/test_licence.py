"""
version: 1
path: tools/ay-integrity/tests/integration/test_licence.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-440
Description: the tool is free software under the GNU GPL version 3 or later — licence text
             in its folder, SPDX expression in its package definition.
"""

import tomllib
from pathlib import Path

import pytest

TOOL = Path(__file__).parents[2]
GPL3_MARKS = [
    "GNU GENERAL PUBLIC LICENSE",
    "Version 3, 29 June 2007",
    "TERMS AND CONDITIONS",
    "END OF TERMS AND CONDITIONS",
    "How to Apply These Terms to Your New Programs",
]


def gpl3_text_problems(text: str) -> list[str]:
    """Marks of the GNU GPL version 3 text missing from `text`."""
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    missing = [m for m in GPL3_MARKS if m not in text]
    return missing if first == GPL3_MARKS[0] else ["first line: " + first, *missing]


@pytest.mark.integration
@pytest.mark.static
@pytest.mark.req("AYI-TEC-440.1")
def test_the_tool_is_licensed_under_gpl3_or_later() -> None:
    licence = TOOL / "LICENSE"
    assert licence.is_file(), "LICENSE missing: curl https://www.gnu.org/licenses/gpl-3.0.txt"
    assert gpl3_text_problems(licence.read_text(encoding="utf-8")) == []
    project = tomllib.loads((TOOL / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["license"] == "GPL-3.0-or-later"
    assert project["license-files"] == ["LICENSE"]
