"""
version: 1
path: tests/deploy/test_locks.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-380
Description: the lock files (locks/<variant>.txt, `make locks`) match the dependencies of
             pyproject.toml — same direct packages, versions inside the declared ranges, a hash
             for every pin — and the image installs only from the lock of its variant.
"""

from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from app.server.config import PYPROJECT_FILE, REPO_ROOT
from app.server.services.inventory import project_metadata
from tests.helpers import read_lock

pytestmark = [pytest.mark.unit, pytest.mark.static]  # inspect files, run no product code

LOCKS = sorted((REPO_ROOT / "locks").glob("*.txt"))
DEPENDENCIES = [Requirement(d) for d in project_metadata(PYPROJECT_FILE)["dependencies"]]


@pytest.mark.req("TR-TEC-380.2")
def test_there_is_a_lock_for_the_default_variant() -> None:
    assert REPO_ROOT / "locks" / "cpu.txt" in LOCKS


@pytest.mark.req("TR-TEC-380.2")
@pytest.mark.parametrize("lock", LOCKS, ids=lambda p: p.name)
def test_lock_has_exactly_the_direct_dependencies_of_pyproject(lock: Path) -> None:
    assert read_lock(lock).direct == {canonicalize_name(r.name) for r in DEPENDENCIES}


@pytest.mark.req("TR-TEC-380.2")
@pytest.mark.parametrize("lock", LOCKS, ids=lambda p: p.name)
def test_locked_versions_are_inside_the_declared_ranges(lock: Path) -> None:
    versions = read_lock(lock).versions
    outside = [
        f"{r.name} {v} not in {r.specifier}"
        for r in DEPENDENCIES
        for v in versions[canonicalize_name(r.name)]
        if not r.specifier.contains(v, prereleases=True)
    ]
    assert outside == []


@pytest.mark.req("TR-TEC-380.1")
@pytest.mark.parametrize("lock", LOCKS, ids=lambda p: p.name)
def test_every_pin_has_a_hash(lock: Path) -> None:
    parsed = read_lock(lock)
    assert parsed.versions and parsed.unhashed == []


@pytest.mark.req("TR-TEC-380.1")
def test_image_installs_only_from_the_lock_of_its_variant_with_hashes() -> None:
    dockerfile = (REPO_ROOT / "docker" / "Dockerfile").read_text(encoding="utf-8")
    installs = [line for line in dockerfile.splitlines() if "pip install" in line]
    assert len(installs) == 1
    assert "--require-hashes" in installs[0] and "--no-deps" in installs[0]
    assert '-r "locks/${TORCH_VARIANT}.txt"' in dockerfile
    assert "requirements.txt" not in dockerfile  # no resolution from pyproject at build time


@pytest.mark.req("TR-TEC-380.2")
def test_read_lock_reports_a_pin_without_hash(tmp_path: Path) -> None:
    lock = tmp_path / "x.txt"
    lock.write_text(
        "demo==1.0 \\\n    --hash=sha256:00\n    # via aytranscriptor (pyproject.toml)\n"
        "other==2.0\n    # via demo\n",
        encoding="utf-8",
    )
    parsed = read_lock(lock)
    assert parsed.versions == {"demo": {"1.0"}, "other": {"2.0"}}
    assert parsed.direct == {"demo"}
    assert parsed.unhashed == ["other"]
