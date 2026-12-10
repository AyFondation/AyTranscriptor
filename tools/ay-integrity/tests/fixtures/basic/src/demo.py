"""
version: 1
path: tools/ay-integrity/tests/fixtures/basic/src/demo.py
project: AyFondation/ay-integrity
requirements: XX-FUN-100
Description: fixture code — read statically by the tests, never imported.
"""


def run() -> str:
    """Run the demo.

    Requirements: XX-FUN-110
    """
    return _helper()


def _helper() -> str:
    return "ok"


class Layers:
    """Layered design.

    Requirements: XX-TEC-100
    """

    def check(self) -> bool:
        return True
