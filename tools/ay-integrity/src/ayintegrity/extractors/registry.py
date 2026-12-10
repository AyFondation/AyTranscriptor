"""
version: 2
path: tools/ay-integrity/src/ayintegrity/extractors/registry.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-120
Description: extractor discovery — the built-in `python`, `js-esm`, `pydantic`, `fastapi`
             (usable without installing the package) plus the plugins of the entry-point group
             `ayintegrity.extractors` (a built-in name wins). An entry point names a class or
             factory called without argument.
"""

from collections.abc import Callable
from importlib.metadata import entry_points

from ayintegrity.extractors.base import Extractor

GROUP = "ayintegrity.extractors"
DEFAULTS = ("python", "js-esm")  # used by file suffix when a component names none
BUILTIN = (*DEFAULTS, "pydantic", "fastapi")


class UnknownExtractor(Exception):
    """No built-in nor installed extractor has this name.

    Requirements: AYI-TEC-120
    """


def _builtin() -> dict[str, Callable[[], Extractor]]:
    from ayintegrity.extractors.fastapi import FastAPIExtractor
    from ayintegrity.extractors.js_esm import JsEsmExtractor
    from ayintegrity.extractors.pydantic import PydanticExtractor
    from ayintegrity.extractors.python import PythonExtractor

    return {
        "python": PythonExtractor,
        "js-esm": JsEsmExtractor,
        "pydantic": PydanticExtractor,
        "fastapi": FastAPIExtractor,
    }


def available() -> list[str]:
    """Names of every extractor (built-in and installed plugins), sorted.

    Requirements: AYI-TEC-120
    """
    return sorted({*BUILTIN, *(ep.name for ep in entry_points(group=GROUP))})


def load_extractor(name: str) -> Extractor:
    """An instance of the named extractor.

    Requirements: AYI-TEC-120
    """
    builtin = _builtin()
    if name in builtin:
        return builtin[name]()
    for entry in entry_points(group=GROUP, name=name):
        factory: Callable[[], Extractor] = entry.load()
        return factory()
    raise UnknownExtractor(f"unknown extractor {name!r} (available: {', '.join(available())})")
