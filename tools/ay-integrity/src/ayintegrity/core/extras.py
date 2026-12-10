"""
version: 1
path: tools/ay-integrity/src/ayintegrity/core/extras.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-410
Description: optional dependencies (extras) — a command needing a missing one stops with a
             message naming the extra to install (CLI exit code 2).
"""

from importlib.util import find_spec


class MissingExtra(Exception):
    """An optional dependency needed by the command is not installed.

    Requirements: AYI-TEC-410
    """

    def __init__(self, extra: str, purpose: str) -> None:
        super().__init__(
            f"{purpose} needs the optional dependencies '{extra}': "
            f"pip install 'ay-integrity[{extra}]'"
        )
        self.extra = extra


def require(module: str, extra: str, purpose: str) -> None:
    """Raise `MissingExtra` when `module` cannot be found.

    Requirements: AYI-TEC-410
    """
    if find_spec(module) is None:
        raise MissingExtra(extra, purpose)
