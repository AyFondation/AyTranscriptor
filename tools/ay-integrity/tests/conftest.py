"""
version: 4
path: tools/ay-integrity/tests/conftest.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-310
Description: shared fixtures — a fresh copy of the `basic` or `api` fixture project per test.
"""

from pathlib import Path

import pytest
from tests.helpers import copy_fixture

from ayintegrity.core.config import Config, load_config

# Fixture projects contain tests that ay-integrity reads statically; pytest must not run them.
collect_ignore = ["fixtures"]

# `pytester` runs the plugin in-process (measured by this suite's coverage).
pytest_plugins = ["pytester"]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Root of a fresh copy of the `basic` fixture project."""
    return copy_fixture("basic", tmp_path)


@pytest.fixture
def api_project(tmp_path: Path) -> Path:
    """Root of a fresh copy of the `api` fixture project (FastAPI, pydantic, layers)."""
    return copy_fixture("api", tmp_path)


@pytest.fixture
def config(project: Path) -> Config:
    """Configuration of the fixture project copy."""
    return load_config(project)
