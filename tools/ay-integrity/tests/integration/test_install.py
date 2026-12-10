"""
version: 1
path: tools/ay-integrity/tests/integration/test_install.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-400
Description: the editable install of the development environment (`pip install -e
             tools/ay-integrity`, done by the dev container) provides the command and the
             pytest plugin.
"""

import shutil
import subprocess
from importlib.metadata import distribution
from pathlib import Path

import pytest
from tests.helpers import SRC

import ayintegrity


@pytest.mark.integration
@pytest.mark.req("AYI-TEC-400.1")
def test_editable_install_provides_the_command_and_the_plugin() -> None:
    entry_points = {(e.group, e.name): e.value for e in distribution("ay-integrity").entry_points}
    assert entry_points[("console_scripts", "ayintegrity")] == "ayintegrity.cli:main"
    assert entry_points[("pytest11", "ayintegrity")] == "ayintegrity.pytest_plugin"
    assert Path(ayintegrity.__file__).parent == SRC / "ayintegrity"  # editable: the source
    command = shutil.which("ayintegrity")
    assert command is not None
    result = subprocess.run([command, "--version"], capture_output=True, text=True, check=False)
    assert (result.returncode, result.stdout.strip()) == (
        0,
        f"ayintegrity {ayintegrity.__version__}",
    )
