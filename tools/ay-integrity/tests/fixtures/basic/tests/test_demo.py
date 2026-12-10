"""
version: 2
path: tools/ay-integrity/tests/fixtures/basic/tests/test_demo.py
project: AyFondation/ay-integrity
requirements: XX-FUN-110, XX-TEC-100
Description: fixture tests — read statically, and run by pytest in ay-integrity's tests.
"""

import pytest
from demo import Layers, run

pytestmark = pytest.mark.unit


@pytest.mark.req("XX-FUN-110.1", "XX-FUN-110.2")
def test_answer() -> None:
    assert run() == "ok"


class TestLayers:
    @pytest.mark.req("XX-TEC-100.1")
    def test_layers(self) -> None:
        assert Layers().check()
