"""
version: 2
path: tools/ay-integrity/tests/integration/test_wheel.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-430, AYI-TEC-440
Description: the built wheel (not the source tree) carries the documents, Claude assets and
             templates: `docs` and `init` work from the unpacked wheel — run alone in a
             subprocess, then in-process with the package resources pointed at it; its
             metadata carries the GPL licence and the LICENSE file.
"""

import subprocess
import sys
import zipfile
from importlib.resources.abc import Traversable
from pathlib import Path

import pytest

from ayintegrity.cli import main
from ayintegrity.resources import asset_dir

TOOL_ROOT = Path(__file__).parents[2]
RUN = (
    "import sys; sys.path.insert(0, sys.argv.pop(1)); import ayintegrity; "
    "assert ayintegrity.__file__.startswith(sys.path[0]), ayintegrity.__file__; "
    "from ayintegrity.cli import main; sys.exit(main(sys.argv[1:]))"
)


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The wheel built from the source tree, unpacked as an installer would."""
    pytest.importorskip("hatchling")
    out = tmp_path_factory.mktemp("wheel")
    subprocess.run(
        [sys.executable, "-m", "hatchling", "build", "-t", "wheel", "-d", str(out)],
        cwd=TOOL_ROOT,
        check=True,
        capture_output=True,
    )
    target = out / "site"
    with zipfile.ZipFile(next(out.glob("*.whl"))) as wheel:
        wheel.extractall(target)
    return target


@pytest.mark.integration
@pytest.mark.req("AYI-TEC-430.1")
def test_the_wheel_alone_runs_docs_and_init(
    site: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", "-c", RUN, str(site), *args],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )

    docs = run("docs", "rules", "R020")
    assert docs.returncode == 0, docs.stderr
    assert "import against the declared layer order" in docs.stdout
    init = run("--root", str(tmp_path), "init", "--prefix", "XX")
    assert init.returncode == 0, init.stderr
    assert "created   .claude/skills/traceable-dev/SKILL.md" in init.stdout
    assert (tmp_path / "Makefile").is_file()

    # In-process, the package resources pointed at the unpacked wheel, no source tree.
    def files(package: str) -> Traversable:
        assert package == "ayintegrity"
        return site / "ayintegrity"

    monkeypatch.setattr("ayintegrity.resources.resources.files", files)
    monkeypatch.setattr("ayintegrity.resources._SOURCE_ROOT", tmp_path / "no-source-tree")
    assert main(["docs", "adopting"]) == 0
    assert capsys.readouterr().out.startswith("<!-- version:")
    with pytest.raises(FileNotFoundError, match="'missing' not found"):
        asset_dir("missing")
    project = tmp_path / "project"
    project.mkdir()
    assert main(["--root", str(project), "init", "--prefix", "XX"]) == 0
    assert "created   requirements/README.md" in capsys.readouterr().out
    assert (site / "ayintegrity/_assets/templates/Makefile.mk").is_file()


@pytest.mark.integration
@pytest.mark.req("AYI-TEC-440.2")
def test_the_wheel_carries_the_licence(site: Path) -> None:
    info = next(site.glob("ay_integrity-*.dist-info"))
    metadata = (info / "METADATA").read_text(encoding="utf-8")
    assert "License-Expression: GPL-3.0-or-later" in metadata.splitlines()
    assert "License-File: LICENSE" in metadata.splitlines()
    assert (info / "licenses/LICENSE").is_file()
