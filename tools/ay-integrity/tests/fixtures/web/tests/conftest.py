"""
version: 1
path: tools/ay-integrity/tests/fixtures/web/tests/conftest.py
project: AyFondation/ay-integrity
requirements: XX-FUN-100
Description: fixture project test setup — the application (static `web/` files, a script
             outside the UI paths, `GET /api/items` answering `ITEMS`), a second server of
             another origin, and a Chromium `page` launched with the plugin's `CHROMIUM_ARGS`.
"""

import functools
import http.server
import json
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page, sync_playwright

from ayintegrity.pytest_plugin import CHROMIUM_ARGS

WEB = Path(__file__).resolve().parents[1] / "web"
ITEMS: dict[str, object] = {"items": [], "total": 3}


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.startswith("/api/items"):
            self._send("application/json", json.dumps(ITEMS).encode())
        elif self.path == "/vendor/lib.js":
            self._send("text/javascript", b"window.vendor = 1;")
        else:
            super().do_GET()

    def _send(self, content_type: str, body: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


def _serve() -> Iterator[str]:
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Handler, directory=str(WEB))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


@pytest.fixture
def app_url() -> Iterator[str]:
    yield from _serve()


@pytest.fixture
def other_origin() -> Iterator[str]:
    yield from _serve()


@pytest.fixture
def page() -> Iterator[Page]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=CHROMIUM_ARGS)
        yield browser.new_page()
        browser.close()
