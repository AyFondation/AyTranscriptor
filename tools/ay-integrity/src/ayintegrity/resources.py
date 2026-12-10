"""
version: 2
path: tools/ay-integrity/src/ayintegrity/resources.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-430
Description: access to shipped assets (docs, Claude files, init templates): inside the wheel under
             `ayintegrity/_assets/`, or in the source tree for editable / source runs.
"""

from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path

_SOURCE_ROOT = Path(__file__).resolve().parents[2]  # tools/ay-integrity/


def asset_dir(name: str) -> Traversable:
    """Directory of a shipped asset group (`docs`, `claude`, `templates`).

    Requirements: AYI-TEC-430
    """
    packaged = resources.files("ayintegrity").joinpath("_assets", name)
    if packaged.is_dir():
        return packaged
    source = _SOURCE_ROOT / name
    if source.is_dir():
        return source
    raise FileNotFoundError(f"asset directory {name!r} not found")
