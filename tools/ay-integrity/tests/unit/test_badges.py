"""
version: 1
path: tools/ay-integrity/tests/unit/test_badges.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-660
Description: badge of the verified requirements — share rounded as in the matrix, colour by
             threshold (green only when every approved `must` requirement is verified).
"""

import pytest

from ayintegrity.report.badges import requirements_badge


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-660.2")
@pytest.mark.parametrize(
    ("approved", "verified", "message", "color"),
    [
        (10, 10, "100 % verified", "green"),
        (0, 0, "100 % verified", "green"),
        (300, 299, "100 % verified", "yellow"),  # rounded to 100 %, yet one is missing
        (10, 8, "80 % verified", "yellow"),
        (100, 79, "79 % verified", "red"),
    ],
)
def test_the_requirements_badge_gives_the_verified_share_and_its_colour(
    approved: int, verified: int, message: str, color: str
) -> None:
    assert requirements_badge(approved, verified) == {
        "schemaVersion": 1,
        "label": "requirements",
        "message": message,
        "color": color,
    }
