"""
version: 6
path: tests/helpers.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-340, TR-TEC-380
Description: helpers shared by every test layer (server + ui): isolated Settings, clean
             environment, reading of the lock files (locks/*.txt).
"""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from packaging.utils import canonicalize_name

from app.server.config import ENV_PREFIX, Settings

_PIN = re.compile(r"^([A-Za-z0-9._-]+)==([^\s;\\]+)")


def make_settings(base: Path, **overrides: Any) -> Settings:
    """Isolated Settings: code defaults + explicit overrides only.

    No `.env`, an empty secrets dir (the repo's secrets/ is never read) and tmp storage.

    Requirements: TR-TEC-340
    """
    secrets_dir = base / "secrets"
    secrets_dir.mkdir(parents=True, exist_ok=True)
    values: dict[str, Any] = {"data_dir": base / "data", "models_dir": base / "models"}
    values.update(overrides)
    return Settings(_env_file=None, _secrets_dir=secrets_dir, **values)


def isolate_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the application's variables (TRANSCRIPTOR_*, secrets) from the environment.

    Requirements: TR-TEC-340
    """
    for name in list(os.environ):
        if name.startswith(ENV_PREFIX) or name == "HF_TOKEN":
            monkeypatch.delenv(name)


@dataclass
class Lock:
    """A lock file of `uv pip compile`: pinned versions per package (one package may have one
    pin per platform), the packages required directly by pyproject.toml, and the pins
    without a hash.

    Requirements: TR-TEC-380
    """

    versions: dict[str, set[str]] = field(default_factory=dict)
    direct: set[str] = field(default_factory=set)
    unhashed: list[str] = field(default_factory=list)


def read_lock(path: Path) -> Lock:
    """Parse a lock file written by `make locks`.

    Requirements: TR-TEC-380
    """
    lock = Lock()
    current = ""
    hashed = True
    for line in path.read_text(encoding="utf-8").splitlines():
        if pin := _PIN.match(line):
            if current and not hashed:
                lock.unhashed.append(current)
            current, hashed = canonicalize_name(pin[1]), False
            lock.versions.setdefault(current, set()).add(pin[2])
        elif line.strip().startswith("--hash=sha256:"):
            hashed = True
        elif "aytranscriptor (pyproject.toml)" in line and current:
            lock.direct.add(current)
    if current and not hashed:
        lock.unhashed.append(current)
    return lock
