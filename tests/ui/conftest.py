"""
version: 7
path: tests/ui/conftest.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-730, TR-TEC-710, TR-TEC-430, TR-TEC-720, TR-FUN-960
Description: live local server for browser tests. Overrides pytest-playwright's
             `base_url`, so tests call page.goto("/"); launches Chromium with the
             ay-integrity `CHROMIUM_ARGS` (JS coverage kept across navigations, TR-TEC-710.2)
             and records every request the browser makes (TR-TEC-430.1). An uncaught
             JavaScript error in the page fails the test. `ui_settings` gives the tests the
             storage of that server (models present, preferences). A second server,
             `jobs_url`, processes recordings with the deterministic fake engines (every model
             "present", upload limit 1 MB); each test using it starts with no job. Pages open
             with a French browser (the interface follows the browser's language, TR-FUN-960.1).
"""

import socket
import threading
import time
from collections.abc import Generator, Iterator
from typing import Any

import httpx
import pytest
import uvicorn
from ayintegrity.pytest_plugin import CHROMIUM_ARGS
from playwright.sync_api import Page, Request

from app.server.config import Settings
from app.server.main import create_app
from app.server.services.jobs import Runtime
from tests.helpers import make_settings
from tests.server.fakes import FakeEngines, models_present

JOBS_UPLOAD_LIMIT = 1_000_000


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="session")
def ui_settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    """Settings of the live server: its own temporary data and models directories."""
    return make_settings(tmp_path_factory.mktemp("ui"), port=_free_port())


def _serve(settings: Settings, runtime: Runtime | None = None) -> Iterator[str]:
    app = create_app(settings) if runtime is None else create_app(settings, runtime=runtime)
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=settings.port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > deadline:
            raise RuntimeError("UI test server did not start")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{settings.port}"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="session")
def base_url(ui_settings: Settings) -> Iterator[str]:
    yield from _serve(ui_settings)


@pytest.fixture(scope="session")
def jobs_settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    """Settings of the server that processes recordings with the fake engines."""
    settings = make_settings(
        tmp_path_factory.mktemp("jobs"), port=_free_port(), max_upload_bytes=JOBS_UPLOAD_LIMIT
    )
    models_present(settings.models_dir)
    return settings


@pytest.fixture(scope="session")
def _jobs_server(jobs_settings: Settings) -> Iterator[tuple[str, FakeEngines]]:
    engines = FakeEngines()
    for url in _serve(jobs_settings, engines.runtime()):
        yield url, engines


@pytest.fixture
def engines(_jobs_server: tuple[str, FakeEngines]) -> Iterator[FakeEngines]:
    """The fake engines of the jobs server, back to their normal behaviour after the test."""
    engines = _jobs_server[1]
    yield engines
    if engines.hold is not None:
        engines.hold.set()
    engines.hold = None
    engines.fail = None


@pytest.fixture
def jobs_url(_jobs_server: tuple[str, FakeEngines], engines: FakeEngines) -> str:
    """URL of the jobs server, with no job left by another test."""
    url = _jobs_server[0]
    with httpx.Client(base_url=url) as client:
        for job in client.get("/api/jobs").json():
            client.delete(f"/api/jobs/{job['id']}")
    return url


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args: dict[str, Any]) -> dict[str, Any]:
    """pytest-playwright launch arguments plus the ay-integrity Chromium flags."""
    args = [*browser_type_launch_args.get("args", []), *CHROMIUM_ARGS]
    return {**browser_type_launch_args, "args": args}


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict[str, Any]) -> dict[str, Any]:
    """pytest-playwright context arguments with a French browser: the tests read the French
    texts, the reference of the requirements."""
    return {**browser_context_args, "locale": "fr-FR"}


@pytest.fixture
def requests_made(page: Page) -> list[str]:
    """URLs of every request the page makes during the test, in order."""
    urls: list[str] = []

    def record(request: Request) -> None:
        urls.append(request.url)

    page.on("request", record)
    return urls


@pytest.fixture(autouse=True)
def no_page_error(request: pytest.FixtureRequest) -> Generator[None, None, None]:
    """Fails a browser test whose page raised an uncaught JavaScript error."""
    if "page" not in request.fixturenames:
        yield
        return
    page: Page = request.getfixturevalue("page")
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield
    assert errors == [], f"uncaught JavaScript errors: {errors}"
