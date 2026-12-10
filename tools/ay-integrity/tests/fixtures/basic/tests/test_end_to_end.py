"""
version: 2
path: tools/ay-integrity/tests/fixtures/basic/tests/test_end_to_end.py
project: AyFondation/ay-integrity
requirements: XX-FUN-100
Description: fixture end-to-end test — read statically, and run by pytest.
"""

import pytest
from demo import run


@pytest.mark.functional
@pytest.mark.req("XX-FUN-100.1")
def test_demo_end_to_end() -> None:
    assert run() == "ok"
