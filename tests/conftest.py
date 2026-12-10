"""
version: 7
path: tests/conftest.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-340, TR-TEC-720, TR-TEC-730, TR-TEC-570
Description: shared fixtures. Tests use the same Settings class as the app, but never
             the developer's `.env` nor TRANSCRIPTOR_* / HF_TOKEN from the shell, and
             always a throw-away data/models directory. No test may load a model: every
             file opened is watched, and a test that opens a model file fails — except the
             real-model tests (marker `models`), which run only on demand with `--models`, and
             find their reference recordings with `reference_recording` (skipped if absent).
"""

import sys
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from app.server.config import Settings
from app.server.main import create_app
from tests.helpers import isolate_environment, make_settings
from tests.recordings import DIRECTORY, Recording, load

MODEL_SUFFIXES = (".bin", ".safetensors", ".ckpt", ".pt", ".pth", ".onnx")
MODELS_OPENED: list[str] = []


def _watch_model_files(event: str, args: tuple[Any, ...]) -> None:
    if event == "open" and isinstance(args[0], str | Path):
        name = str(args[0])
        if name.endswith(MODEL_SUFFIXES):
            MODELS_OPENED.append(name)


sys.addaudithook(_watch_model_files)


def pytest_addoption(parser: pytest.Parser) -> None:
    """`--models`: run the real-model tests.

    Requirements: TR-TEC-570
    """
    parser.addoption("--models", action="store_true", help="run the real-model tests (slow)")


def pytest_configure(config: pytest.Config) -> None:
    """The `models` marker.

    Requirements: TR-TEC-570
    """
    config.addinivalue_line("markers", "models: uses the real models of models/, on demand")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Real-model tests are skipped unless `--models` is given.

    Requirements: TR-TEC-570
    """
    if config.getoption("--models"):
        return
    on_demand = pytest.mark.skip(reason="real models: run with --models")
    for item in items:
        if "models" in item.keywords:
            item.add_marker(on_demand)


@pytest.fixture(autouse=True)
def _no_model_loaded(request: pytest.FixtureRequest) -> Iterator[None]:
    MODELS_OPENED.clear()
    yield
    if request.node.get_closest_marker("models") is None:
        assert not MODELS_OPENED, f"a test loaded a model file: {MODELS_OPENED}"


def find_recording(recording_id: str, directory: Path = DIRECTORY) -> Recording:
    """A reference recording of `recordings.toml`, its test skipped if not downloaded yet.

    Requirements: TR-TEC-570
    """
    found = next(r for r in load() if r.id == recording_id)
    if not (found.wav(directory).is_file() and found.reference(directory).is_file()):
        pytest.skip(
            f"reference recording {recording_id} not downloaded: run `make test-recordings`"
        )
    return found


@pytest.fixture
def reference_recording() -> Callable[[str], Recording]:
    """Gives a reference recording by id (`summre-fr`, `ami-en`), or skips the test.

    Requirements: TR-TEC-570
    """
    return find_recording


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    isolate_environment(monkeypatch)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Isolated settings with temporary storage.

    Requirements: TR-TEC-340
    """
    return make_settings(tmp_path)


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    """The application built with the isolated settings.

    Requirements: TR-TEC-340
    """
    return create_app(settings)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """HTTP client calling the application in-process.

    Requirements: TR-TEC-340
    """
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
