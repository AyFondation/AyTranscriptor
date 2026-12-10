"""
version: 2
path: tools/ay-integrity/tests/integration/test_plugin_browser.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-330, AYI-FUN-340
Description: the pytest plugin on the `web` fixture (Chromium, run in-process through
             `pytester`) — per-test JavaScript coverage of the UI files only (other scripts
             ignored, coverage kept across navigations, files no page loaded measured), and
             runtime validation of the exchanges with the application (R030), other origins
             excepted.
"""

import json
import os
from pathlib import Path
from typing import Any

import pytest
from tests.helpers import copy_fixture, run_pytest_inprocess

pytest.importorskip("playwright.sync_api")

TESTS = "tests/test_ui.py"
# pytester moves HOME: point Playwright to the browsers of the real home.
BROWSERS = os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or str(Path.home() / ".cache/ms-playwright")


@pytest.fixture
def web_run(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> tuple[pytest.RunResult, dict[str, Any]]:
    root = copy_fixture("web", tmp_path)
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", BROWSERS)
    result = run_pytest_inprocess(pytester, monkeypatch, root)
    run: dict[str, Any] = json.loads((root / ".ayintegrity/test-run.json").read_text("utf-8"))
    return result, run


def by_name(run: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {t["nodeid"].removeprefix(f"{TESTS}::"): t for t in run["tests"]}


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-330.1")
def test_each_browser_test_records_the_ui_lines_it_ran(
    web_run: tuple[pytest.RunResult, dict[str, Any]],
) -> None:
    _result, run = web_run
    tests = by_name(run)
    assert tests["test_count"]["lines"] == {
        "web/js/app.js": [9, 11, 12, 13, 14, 15, 16, 22],
        "web/js/view.js": [8, 9, 12, 13],
    }
    assert tests["test_navigation"]["lines"]["web/js/other.js"] == [8]
    assert "web/js/app.js" in tests["test_navigation"]["lines"]  # first page kept


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-330.2", "AYI-FUN-330.4")
def test_only_ui_files_are_measured_and_unloaded_ones_count_as_uncovered(
    web_run: tuple[pytest.RunResult, dict[str, Any]],
) -> None:
    _result, run = web_run
    assert run["files"] == {
        "web/js/app.js": {
            "statements": 11, "covered_lines": 8, "branches": 0, "covered_branches": 0,
            "missing": [18, 19, 20],
        },
        "web/js/other.js": {
            "statements": 1, "covered_lines": 1, "branches": 0, "covered_branches": 0,
            "missing": [],
        },
        "web/js/unused.js": {
            "statements": 3, "covered_lines": 0, "branches": 0, "covered_branches": 0,
            "missing": [8, 9, 10],
        },
        "web/js/view.js": {
            "statements": 6, "covered_lines": 4, "branches": 0, "covered_branches": 0,
            "missing": [10, 11],
        },
    }  # fmt: skip
    assert not any("vendor" in rel for t in run["tests"] for rel in t["lines"])


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-340.1")
def test_an_exchange_not_matching_the_contract_fails_the_test_with_r030(
    web_run: tuple[pytest.RunResult, dict[str, Any]],
) -> None:
    result, run = web_run
    outcomes = {name: t["outcome"] for name, t in by_name(run).items()}
    assert outcomes == {
        "test_count": "passed",
        "test_wrong_type": "failed",
        "test_missing_field": "failed",
        "test_other_origin": "passed",
        "test_navigation": "passed",
    }
    output = result.stdout.str()
    where = "`list_items_api_items_get` (GET /api/items) response 200"
    assert f"R030 {where} $.items[0].name: expected string, got integer" in output
    assert f"R030 {where} $.total: expected integer, got string" in output
    assert f"R030 {where} $.total: required field missing" in output


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-340.2")
def test_exchanges_with_another_origin_are_not_validated(
    web_run: tuple[pytest.RunResult, dict[str, Any]],
) -> None:
    result, run = web_run
    assert by_name(run)["test_other_origin"]["outcome"] == "passed"
    assert "not checked" not in result.stdout.str()
