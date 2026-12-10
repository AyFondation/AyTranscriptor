"""
version: 3
path: tests/server/functional/test_direct_run.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-610
Description: direct run — the entry point of `python -m app.server`, started with the default
             settings (temporary storage), serves the UI on http://127.0.0.1:8000/.
"""

import socket
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from fastapi import FastAPI

import app.server.__main__ as entry
from tests.helpers import make_settings

pytestmark = pytest.mark.functional


@pytest.mark.req("TR-TEC-610.1")
def test_direct_run_serves_the_ui_on_the_default_address(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", 8000)) == 0:
            pytest.skip("port 8000 already in use")
    defaults = make_settings(tmp_path)
    servers: list[uvicorn.Server] = []

    def run(application: FastAPI, host: str, port: int) -> None:  # uvicorn.run, stoppable
        server = uvicorn.Server(
            uvicorn.Config(application, host=host, port=port, log_level="warning")
        )
        servers.append(server)
        server.run()

    monkeypatch.setattr(entry, "get_settings", lambda: defaults)
    monkeypatch.setattr(uvicorn, "run", run)  # the module object app.server.__main__ calls
    thread = threading.Thread(target=entry.main, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not (servers and servers[0].started):
            assert time.monotonic() < deadline, "server did not start"
            time.sleep(0.05)
        response = httpx.get("http://127.0.0.1:8000/", timeout=5, trust_env=False)
        assert response.status_code == 200
        assert "Transcripteur" in response.text
    finally:
        if servers:
            servers[0].should_exit = True
        thread.join(timeout=5)
