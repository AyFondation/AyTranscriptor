"""
version: 2
path: tests/server/unit/test_inventory.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-690, TR-TEC-800
Description: the inventory — licence read from package metadata, the closure of the
             application's dependencies taken from the installed packages, ffmpeg with its
             version and licence, CUDA / cuDNN when installed, the catalogue models, the
             application itself, and the CycloneDX form.
"""

import importlib.metadata as md
import re
import shutil
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from app.server.adapters.system import Program, ffmpeg, ffmpeg_licence
from app.server.config import CATALOGUE_FILE, PYPROJECT_FILE
from app.server.models.about import About
from app.server.models.catalogue import load_catalogue
from app.server.services.inventory import (
    build_about,
    cyclonedx,
    gpu_runtime,
    licence_of,
    project_metadata,
    python_libraries,
)

pytestmark = pytest.mark.unit

CATALOGUE = load_catalogue(CATALOGUE_FILE)
FFMPEG = Program("7.1", "LGPL-2.1-or-later")


@pytest.fixture
def about() -> About:
    """Computed in each test (the library list is cached for the process otherwise)."""
    python_libraries.cache_clear()
    return build_about(PYPROJECT_FILE, CATALOGUE, FFMPEG)


def _metadata(tmp_path: Path, *lines: str) -> md.PackageMetadata:
    info = tmp_path / "demo-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(
        "\n".join(["Metadata-Version: 2.4", "Name: demo", "Version: 1.0", *lines]) + "\n",
        encoding="utf-8",
    )
    return md.PathDistribution(info).metadata


@pytest.mark.req("TR-TEC-690.1", "TR-TEC-800.3")
@pytest.mark.parametrize(
    ("lines", "licence"),
    [
        (
            ["License-Expression: Apache-2.0 OR BSD-2-Clause", "License: MIT"],
            "Apache-2.0 OR BSD-2-Clause",
        ),
        (["License: MIT"], "MIT"),
        (["License: Apache 2.0 License"], "Apache-2.0"),
        (["License: MPL-2.0 AND MIT"], "MPL-2.0 AND MIT"),
        (["License: UNKNOWN", "Classifier: License :: OSI Approved :: MIT License"], "MIT"),
        (
            [
                "License: Copyright (c) 2015\n        long text",
                "Classifier: License :: OSI Approved :: BSD License",
            ],
            "BSD",
        ),
        (
            [
                "Classifier: License :: OSI Approved :: Apache Software License",
                "Classifier: License :: OSI Approved :: MIT License",
            ],
            "Apache-2.0 OR MIT",
        ),
        (
            [
                "License: NVIDIA Proprietary Software",
                "Classifier: License :: Other/Proprietary License",
            ],
            "Other/Proprietary License",
        ),
        (["Classifier: License :: OSI Approved"], "unknown"),
        (["Classifier: Programming Language :: Python :: 3"], "unknown"),
        ([], "unknown"),
    ],
)
def test_licence_is_read_from_package_metadata(
    tmp_path: Path, lines: list[str], licence: str
) -> None:
    assert licence_of(_metadata(tmp_path, *lines)) == licence


@pytest.mark.req("TR-TEC-690.1")
def test_every_needed_library_is_listed_with_its_installed_version(about: About) -> None:
    libraries = {c.name: c for c in about.components if c.kind == "library"}
    direct = [Requirement(r) for r in project_metadata(PYPROJECT_FILE)["dependencies"]]
    technical = ["torch", "ctranslate2", "onnxruntime", "uvloop", "httptools"]  # transitive
    for name in [r.name for r in direct] + technical:
        assert canonicalize_name(name) in libraries, name
    for name, component in libraries.items():
        assert component.version == md.version(name)
        assert component.licence  # an expression, or "unknown"
    assert "pytest" not in libraries  # tools of the tests are not run by the application


@pytest.mark.req("TR-TEC-690.1")
def test_every_installed_dependency_of_a_listed_library_is_listed(about: About) -> None:
    listed = {c.name for c in about.components if c.kind == "library"}
    missing = set()
    for name in listed:
        for text in md.distribution(name).requires or []:
            requirement = Requirement(text)
            if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
                continue
            try:
                md.distribution(requirement.name)
            except md.PackageNotFoundError:
                continue  # not installed, so not running
            if canonicalize_name(requirement.name) not in listed:
                missing.add(f"{requirement.name} (needed by {name})")
    assert missing == set()


@pytest.mark.req("TR-TEC-690.2")
def test_ffmpeg_is_listed_with_its_version_and_licence(about: About) -> None:
    assert next(c for c in about.components if c.kind == "system").model_dump() == {
        "kind": "system",
        "name": "ffmpeg",
        "version": "7.1",
        "licence": "LGPL-2.1-or-later",
    }
    absent = build_about(PYPROJECT_FILE, CATALOGUE, None)
    ffmpeg_entry = next(c for c in absent.components if c.name == "ffmpeg")
    assert (ffmpeg_entry.version, ffmpeg_entry.licence) == ("unknown", "unknown")


@pytest.mark.req("TR-TEC-690.2")
@pytest.mark.parametrize(
    ("configuration", "licence"),
    [
        ("configuration: --prefix=/usr --enable-shared", "LGPL-2.1-or-later"),
        ("configuration: --enable-version3 --enable-shared", "LGPL-3.0-or-later"),
        ("configuration: --enable-gpl --enable-libx264", "GPL-2.0-or-later"),
        ("configuration: --enable-gpl --enable-version3", "GPL-3.0-or-later"),
    ],
)
def test_ffmpeg_licence_follows_its_build_options(configuration: str, licence: str) -> None:
    assert ffmpeg_licence(configuration) == licence


@pytest.mark.req("TR-TEC-690.2")
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not on PATH")
def test_installed_ffmpeg_is_probed() -> None:
    found = ffmpeg()
    assert found is not None
    assert re.match(r"^n?\d+\.\d+", found.version)  # e.g. 4.4.2-0ubuntu0.22.04.1, n7.1
    assert found.licence in {
        f"{f}-{v}-or-later"
        for f, v in [("LGPL", "2.1"), ("LGPL", "3.0"), ("GPL", "2.0"), ("GPL", "3.0")]
    }


@pytest.mark.req("TR-TEC-690.3")
def test_every_catalogue_model_is_listed_with_id_revision_and_licence(about: About) -> None:
    models = [(c.name, c.version, c.licence) for c in about.components if c.kind == "model"]
    assert models == [(e.hf_id, e.revision, e.licence) for e in CATALOGUE.entries]


@pytest.mark.req("TR-TEC-800.2")
def test_the_application_is_listed_with_its_licence(about: About) -> None:
    assert about.application.model_dump() == {
        "kind": "application",
        "name": "aytranscriptor",
        "version": project_metadata(PYPROJECT_FILE)["version"],
        "licence": "GPL-3.0-or-later",
    }


@pytest.mark.req("TR-TEC-690.1", "TR-TEC-800.2")
def test_cyclonedx_form_of_the_inventory(about: About) -> None:
    bom = cyclonedx(about)
    assert (bom["bomFormat"], bom["specVersion"], bom["version"]) == ("CycloneDX", "1.6", 1)
    assert bom["serialNumber"].startswith("urn:uuid:")
    assert bom["metadata"]["component"]["licenses"] == [{"expression": "GPL-3.0-or-later"}]
    by_ref = {c["bom-ref"]: c for c in bom["components"]}
    assert len(by_ref) == len(about.components)
    fastapi = by_ref["library:fastapi"]
    assert fastapi["type"] == "library"
    assert fastapi["purl"] == f"pkg:pypi/fastapi@{md.version('fastapi')}"
    assert fastapi["licenses"] == [{"expression": "MIT"}]
    model = by_ref["model:pyannote/speaker-diarization-community-1"]
    assert model["type"] == "machine-learning-model"
    assert model["version"] == "3533c8cf8e369892e6b79ff1bf80f7b0286a54ee"
    assert model["purl"].startswith("pkg:huggingface/pyannote/speaker-diarization-community-1@")
    assert model["licenses"] == [{"expression": "CC-BY-4.0"}]
    unknown = [c for c in about.components if c.licence == "unknown"]
    assert all("licenses" not in by_ref[f"{c.kind}:{c.name}"] for c in unknown)
    generic_bsd = [c for c in about.components if c.licence == "BSD"]
    assert all(
        by_ref[f"{c.kind}:{c.name}"]["licenses"] == [{"license": {"name": "BSD"}}]
        for c in generic_bsd
    )


def _nvidia_wheel(site: Path, name: str, version: str) -> None:
    """Metadata as the NVIDIA wheels declare it."""
    info = site / f"{name.replace('-', '_')}-{version}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(
        f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\n"
        "License: NVIDIA Proprietary Software\n"
        "Classifier: License :: Other/Proprietary License\n",
        encoding="utf-8",
    )


@pytest.mark.req("TR-TEC-690.2")
def test_cuda_and_cudnn_are_listed_when_their_wheels_are_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _nvidia_wheel(tmp_path, "nvidia-cuda-runtime-cu12", "12.8.90")
    _nvidia_wheel(tmp_path, "nvidia-cudnn-cu12", "9.10.2.21")
    monkeypatch.syspath_prepend(str(tmp_path))
    python_libraries.cache_clear()

    system = {
        c.name: c
        for c in build_about(PYPROJECT_FILE, CATALOGUE, FFMPEG).components
        if c.kind == "system"
    }

    assert (system["CUDA"].version, system["cuDNN"].version) == ("12.8.90", "9.10.2.21")
    assert system["cuDNN"].licence == "Other/Proprietary License"


@pytest.mark.req("TR-TEC-690.2")
def test_no_gpu_runtime_without_its_wheels() -> None:
    installed = {d.metadata["Name"] for d in md.distributions()}
    expected = {"nvidia-cuda-runtime-cu12", "nvidia-cudnn-cu12"} & installed
    assert len(gpu_runtime()) == len(expected)
