"""
version: 2
path: tools/ay-integrity/tests/unit/test_plugin_browser_parts.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-330, AYI-FUN-340
Description: the browser parts of the pytest plugin with fake Playwright objects, measured
             directly by this suite (in-process runs of the plugin measure themselves, J43) —
             CDP coverage started and taken, browsers without CDP, exchanges recorded only for
             the page's origin, R030 failure at the end of the test, JS lines merged into the
             test run.
"""

from pathlib import Path
from typing import Any, cast

import pytest
from tests.helpers import copy_fixture

from ayintegrity.contracts.runtime import load_contract
from ayintegrity.core.config import load_config
from ayintegrity.pytest_plugin import _BROWSER, BrowserRun, Recorder

APP = "http://127.0.0.1:8000"


class FakeCDP:
    def __init__(self, scripts: list[dict[str, Any]], fail_take: bool = False) -> None:
        self.sent: list[str] = []
        self.scripts = scripts
        self.fail_take = fail_take

    def send(self, method: str, params: dict[str, Any] | None = None) -> Any:
        self.sent.append(method)
        if method == "Profiler.takePreciseCoverage":
            if self.fail_take:
                raise RuntimeError("Target page, context or browser has been closed")
            return {"result": self.scripts}
        return {}


class FakeContext:
    def __init__(self, cdp: FakeCDP | None) -> None:
        self.cdp = cdp

    def new_cdp_session(self, page: Any) -> FakeCDP:
        if self.cdp is None:
            raise RuntimeError("CDP session is only available in Chromium")
        return self.cdp


class FakePage:
    def __init__(self, cdp: FakeCDP | None) -> None:
        self.context = FakeContext(cdp)
        self.handlers: dict[str, Any] = {}

    def on(self, event: str, handler: Any) -> None:
        self.handlers[event] = handler


class FakeFrame:
    def __init__(self, url: str | None) -> None:
        self._url = url

    @property
    def url(self) -> str:
        if self._url is None:
            raise RuntimeError("Service Worker requests do not have an associated frame")
        return self._url


class FakeRequest:
    def __init__(self, url: str, frame: str | None, body: bytes | None = None) -> None:
        self.url = url
        self.method = "POST" if body else "GET"
        self.frame = FakeFrame(frame)
        self.headers = {"content-type": "application/json"} if body else {}
        self.post_data_buffer = body


class FakeResponse:
    def __init__(self, request: FakeRequest, content_type: str, body: bytes | None) -> None:
        self.request = request
        self.status = 200
        self.headers = {"content-type": content_type}
        self._body = body

    def body(self) -> bytes:
        if self._body is None:
            raise RuntimeError("Response body is unavailable")
        return self._body


CONTRACT = load_contract(Path(__file__).parents[1] / "fixtures/api/contracts/openapi.json")


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-330.1")
def test_coverage_is_started_before_the_test_and_taken_after() -> None:
    cdp = FakeCDP([{"url": f"{APP}/js/app.js", "functions": []}])
    run = BrowserRun(FakePage(cdp), None)
    assert cdp.sent == [
        "Profiler.enable",
        "Debugger.enable",
        "Debugger.setSkipAllPauses",
        "Profiler.startPreciseCoverage",
    ]
    assert run.coverage() == [{"url": f"{APP}/js/app.js", "functions": []}]
    assert cdp.sent[-2:] == ["Profiler.takePreciseCoverage", "Profiler.stopPreciseCoverage"]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-330.1")
def test_without_cdp_or_after_the_page_closed_there_is_no_coverage() -> None:
    assert BrowserRun(FakePage(None), None).coverage() == []  # Firefox, WebKit
    assert BrowserRun(FakePage(FakeCDP([], fail_take=True)), None).coverage() == []


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-340.1", "AYI-FUN-340.2")
def test_only_exchanges_with_the_page_origin_are_recorded() -> None:
    page = FakePage(FakeCDP([]))
    run = BrowserRun(page, CONTRACT)
    respond = page.handlers["response"]
    respond(FakeResponse(FakeRequest(f"{APP}/api/items", f"{APP}/"), "application/json", b"{}"))
    respond(
        FakeResponse(FakeRequest("http://other:9/api/items", f"{APP}/"), "application/json", b"{}")
    )
    respond(FakeResponse(FakeRequest(f"{APP}/api/items", None), "application/json", b"{}"))
    respond(
        FakeResponse(FakeRequest(f"{APP}/api/items", f"{APP}/", b"{}"), "application/json", None)
    )
    respond(FakeResponse(FakeRequest(f"{APP}/audio", f"{APP}/"), "audio/wav", None))
    assert [(e.method, e.path, e.request_body, e.response_body) for e in run.exchanges] == [
        ("GET", "/api/items", None, b"{}"),
        ("POST", "/api/items", b"{}", None),  # body gone: not validated
        ("GET", "/audio", None, None),  # not JSON: body not read
    ]


class FakeItem:
    def __init__(self) -> None:
        self.stash = pytest.Stash()


def recorder(root: Path) -> Recorder:
    return Recorder(cast(pytest.Config, None), load_config(root), None)


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-340.1")
def test_a_mismatching_exchange_fails_the_test_at_the_end_of_its_call(tmp_path: Path) -> None:
    item = FakeItem()
    run = BrowserRun(FakePage(FakeCDP([])), CONTRACT)
    item.stash[_BROWSER] = run
    page_url = f"{APP}/"
    run.on_response(
        FakeResponse(
            FakeRequest(f"{APP}/api/items", page_url), "application/json", b'{"items": []}'
        )
    )
    hook = recorder(copy_fixture("web", tmp_path)).pytest_runtest_call(cast(pytest.Item, item))
    next(hook)
    with pytest.raises(pytest.fail.Exception, match=r"R030 .* \$\.total: required field missing"):
        hook.send(None)


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-330.2", "AYI-FUN-330.4")
def test_js_lines_join_the_test_and_every_ui_file_is_measured(tmp_path: Path) -> None:
    root = copy_fixture("web", tmp_path)
    rec = recorder(root)
    view = (root / "web/js/view.js").read_text(encoding="utf-8")
    rec.add_js(
        "t::one",
        [
            {
                "url": f"{APP}/js/view.js",
                "functions": [{"ranges": [{"startOffset": 0, "endOffset": len(view), "count": 1}]}],
            },
            {"url": f"{APP}/vendor/lib.js", "functions": []},
        ],
    )
    lines: dict[str, dict[str, list[int]]] = {"t::one": {"src/x.py": [3]}}
    files = rec._merge_js(lines, {})
    assert lines["t::one"] == {"src/x.py": [3], "web/js/view.js": [8, 9, 10, 11, 12, 13]}
    assert sorted(files) == [
        "web/js/app.js",
        "web/js/other.js",
        "web/js/unused.js",
        "web/js/view.js",
    ]
    assert (files["web/js/view.js"].statements, files["web/js/view.js"].covered_lines) == (6, 6)
    assert files["web/js/app.js"].covered_lines == 0
    assert recorder(root)._merge_js({}, {}) == {}  # no browser test: nothing added
