"""
version: 4
path: app/server/services/inventory.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-690, TR-TEC-800, TR-FUN-950, TR-FUN-190
Description: the inventory of everything the application runs — its own version and licence
             (pyproject.toml), every Python library it needs (the closure of its declared
             dependencies, extras and environment markers evaluated, read from the installed
             packages), ffmpeg, CUDA and cuDNN when installed (GPU image) and the catalogue
             models, the engine and voices that made the example's sound (example.json) —
             and its CycloneDX JSON form.
"""

import importlib.metadata as md
import json
import re
import tomllib
import uuid
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

from app.server.adapters.system import Program
from app.server.models.about import UNKNOWN, About, Component
from app.server.models.catalogue import Catalogue

CYCLONEDX_TYPES = {
    "application": "application",
    "library": "library",
    "system": "application",
    "model": "machine-learning-model",
    "example": "data",
}

# Trove classifiers ("License :: OSI Approved :: …") → SPDX identifiers.
_CLASSIFIERS = {
    "MIT License": "MIT",
    "BSD License": "BSD",  # the classifier does not say which BSD variant
    "Apache Software License": "Apache-2.0",
    "Python Software Foundation License": "PSF-2.0",
    "Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
    "ISC License (ISCL)": "ISC",
    "GNU Lesser General Public License v3 (LGPLv3)": "LGPL-3.0-only",
    "GNU Lesser General Public License v2 or later (LGPLv2+)": "LGPL-2.1-or-later",
    "GNU General Public License v3 (GPLv3)": "GPL-3.0-only",
    "GNU General Public License v3 or later (GPLv3+)": "GPL-3.0-or-later",
    "The Unlicense (Unlicense)": "Unlicense",
}
# Free-text `License:` fields seen in practice → SPDX identifiers.
_ALIASES = {
    "mit license": "MIT",
    "apache": "Apache-2.0",
    "apache 2.0": "Apache-2.0",
    "apache 2.0 license": "Apache-2.0",
    "apache license 2.0": "Apache-2.0",
    "apache license, version 2.0": "Apache-2.0",
    "bsd": "BSD",
    "3-clause bsd license": "BSD-3-Clause",
    "psfl": "PSF-2.0",
}
# GPU image: CUDA and cuDNN are installed as pip wheels with torch (TR-TEC-690.2).
_GPU_RUNTIME = {"CUDA": "nvidia-cuda-runtime-cu12", "cuDNN": "nvidia-cudnn-cu12"}
_SPDX_EXPRESSION = re.compile(r"^[A-Za-z0-9.+-]+(?: (?:AND|OR|WITH) [A-Za-z0-9.+-]+)*$")


def licence_of(metadata: md.PackageMetadata) -> str:
    """The SPDX licence expression of a package: `License-Expression`, else a short
    `License` field, else its licence classifiers (several: either), else `unknown`.

    Requirements: TR-TEC-690, TR-TEC-800
    """
    expression = (metadata.get("License-Expression") or "").strip()
    if expression:
        return expression
    text = (metadata.get("License") or "").strip()
    if text and "\n" not in text and text.upper() != "UNKNOWN":
        if text.lower() in _ALIASES:
            return _ALIASES[text.lower()]
        if _SPDX_EXPRESSION.match(text):
            return text
    found = [
        _CLASSIFIERS.get(c.rsplit(" :: ", 1)[-1], c.rsplit(" :: ", 1)[-1])
        for c in metadata.get_all("Classifier") or []
        if c.startswith("License :: ") and c != "License :: OSI Approved"  # alone: says nothing
    ]
    return " OR ".join(dict.fromkeys(found)) or UNKNOWN


def project_metadata(pyproject: Path) -> dict[str, Any]:
    """The `[project]` table of the application's pyproject.toml.

    Requirements: TR-TEC-690
    """
    with pyproject.open("rb") as f:
        project: dict[str, Any] = tomllib.load(f)["project"]
    return project


@cache
def python_libraries(dependencies: tuple[str, ...]) -> tuple[Component, ...]:
    """Every installed package needed by these requirements, transitively, sorted by name.
    A dependency that is not installed is left out (it cannot be running).

    Requirements: TR-TEC-690
    """
    found: dict[str, tuple[md.Distribution, set[str]]] = {}
    todo = [(text, "") for text in dependencies]
    while todo:
        text, extra = todo.pop()
        try:
            requirement = Requirement(text)
        except InvalidRequirement:
            continue
        if requirement.marker and not requirement.marker.evaluate({"extra": extra}):
            continue
        name = canonicalize_name(requirement.name)
        try:
            dist = found[name][0] if name in found else md.distribution(requirement.name)
        except md.PackageNotFoundError:
            continue
        known = found.get(name, (dist, set()))[1]
        if name in found and set(requirement.extras) <= known:
            continue
        extras = known | set(requirement.extras)
        found[name] = (dist, extras)
        todo += [(r, e) for r in dist.requires or [] for e in ("", *sorted(extras))]
    return tuple(
        Component(
            kind="library",
            name=name,
            version=dist.version,
            licence=licence_of(dist.metadata),
        )
        for name, (dist, _) in sorted(found.items())
    )


def gpu_runtime() -> list[Component]:
    """CUDA and cuDNN, with the version and licence of the wheels that install them; none on
    a machine without them (CPU image, direct run without GPU).

    Requirements: TR-TEC-690
    """
    found = []
    for name, package in _GPU_RUNTIME.items():
        try:
            dist = md.distribution(package)
        except md.PackageNotFoundError:
            continue
        found.append(
            Component(
                kind="system", name=name, version=dist.version, licence=licence_of(dist.metadata)
            )
        )
    return found


def example_components(example: Path) -> list[Component]:
    """The synthesis engine and the voices of the example's sound, as `make example-audio`
    recorded them; none when the file is missing.

    Requirements: TR-FUN-190, TR-FUN-950
    """
    try:
        data = json.loads(example.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    engine = data["engine"]
    components = [
        Component(
            kind="example",
            name=engine["name"],
            version=engine["version"],
            licence=engine["licence"],
        )
    ]
    for voice in data["voices"].values():
        for model in voice["models"].values():
            components.append(
                Component(
                    kind="example",
                    name=Path(model["model"]).stem,
                    version=voice["revision"],
                    licence=model["licence"],
                )
            )
    return components


def build_about(
    pyproject: Path, catalogue: Catalogue, ffmpeg: Program | None, example: Path | None = None
) -> About:
    """The inventory: application, libraries, ffmpeg (and CUDA, cuDNN), catalogue models,
    the engine and voices of the example.

    Requirements: TR-TEC-690, TR-TEC-800, TR-FUN-950, TR-FUN-190
    """
    project = project_metadata(pyproject)
    application = Component(
        kind="application",
        name=project["name"],
        version=project.get("version", UNKNOWN),
        licence=project.get("license", UNKNOWN),
    )
    system = [
        Component(
            kind="system",
            name="ffmpeg",
            version=ffmpeg.version if ffmpeg else UNKNOWN,
            licence=ffmpeg.licence if ffmpeg else UNKNOWN,
        ),
        *gpu_runtime(),
    ]
    models = [
        Component(kind="model", name=e.hf_id, version=e.revision, licence=e.licence)
        for e in catalogue.entries
    ]
    libraries = list(python_libraries(tuple(project.get("dependencies", []))))
    voices = example_components(example) if example else []
    return About(application=application, components=libraries + system + models + voices)


def _licences(licence: str) -> list[dict[str, Any]]:
    if licence == UNKNOWN:
        return []
    if _SPDX_EXPRESSION.match(licence) and "BSD" not in licence.split():
        return [{"expression": licence}]
    return [{"license": {"name": licence}}]


def _purl(component: Component) -> str | None:
    if component.kind == "library":
        return f"pkg:pypi/{component.name}@{component.version}"
    if component.kind == "model":
        return f"pkg:huggingface/{component.name}@{component.version}"
    return None


def _cyclonedx_component(component: Component) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "type": CYCLONEDX_TYPES[component.kind],
        "bom-ref": f"{component.kind}:{component.name}",
        "name": component.name,
        "version": component.version,
    }
    if licences := _licences(component.licence):
        entry["licenses"] = licences
    if purl := _purl(component):
        entry["purl"] = purl
    return entry


def cyclonedx(about: About) -> dict[str, Any]:
    """The inventory as a CycloneDX 1.6 JSON document.

    Requirements: TR-TEC-690, TR-TEC-800, TR-FUN-950
    """
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
            "component": _cyclonedx_component(about.application),
        },
        "components": [_cyclonedx_component(c) for c in about.components],
    }
