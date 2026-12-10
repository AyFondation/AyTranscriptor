"""
version: 4
path: tests/ui/test_local_assets.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-430, TR-FUN-970
Description: the UI loads nothing from outside the server — every request of a whole session
             goes to the application's origin; text uses the system fonts, no font file; a
             script changed on the server is the one the browser runs at the next load.
"""

import os
import re
import shutil
import time
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from app.server import main
from app.server.config import UI_DIR
from tests.helpers import make_settings
from tests.ui.conftest import _free_port, _serve
from tests.ui.editor import open_example, tick

pytestmark = pytest.mark.functional


@pytest.mark.req("TR-TEC-430.1")
def test_every_request_goes_to_the_application(
    page: Page, base_url: str, requests_made: list[str]
) -> None:
    open_example(page)
    page.get_by_role("button", name="Télécharger").click()
    page.get_by_role("button", name="Texte simple").click()
    tick(page, 500)
    page.wait_for_load_state("networkidle")
    assert requests_made
    assert [u for u in requests_made if not u.startswith(base_url + "/")] == []


@pytest.mark.req("TR-TEC-430.2")
def test_text_uses_the_system_fonts_and_no_font_file_is_loaded(
    page: Page, requests_made: list[str]
) -> None:
    page.goto("/")
    page.wait_for_load_state("networkidle")
    faces = page.evaluate(
        """() => [...document.styleSheets].flatMap(s => [...s.cssRules])
                 .filter(r => r instanceof CSSFontFaceRule).length"""
    )
    assert faces == 0
    assert [u for u in requests_made if re.search(r"\.(woff2?|ttf|otf)$|fonts\.", u)] == []
    family = page.evaluate("getComputedStyle(document.body).fontFamily")
    assert family.startswith("ui-rounded,")
    assert family.endswith("sans-serif")


DAY = 86_400


def _date(path: Path, days_ago: int) -> None:
    then = time.time() - days_ago * DAY
    os.utime(path, (then, then))


@pytest.mark.req("TR-FUN-970.2")
def test_a_script_changed_on_the_server_is_run_at_the_next_load(
    page: Page, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ui = shutil.copytree(UI_DIR, tmp_path / "ui")
    for path in ui.rglob("*"):
        _date(path, 30)  # old files: a browser would keep them for days without a rule
    script = ui / "js" / "app.js"
    original = script.read_text(encoding="utf-8")
    script.write_text(original + "\ndocument.documentElement.dataset.v = '1';\n", "utf-8")
    _date(script, 30)
    monkeypatch.setattr(main, "UI_DIR", ui)
    server = _serve(make_settings(tmp_path / "server", port=_free_port()))
    url = next(server)
    try:
        page.goto(url)
        expect(page.locator("html")).to_have_attribute("data-v", "1")
        script.write_text(original + "\ndocument.documentElement.dataset.v = '2';\n", "utf-8")
        _date(script, 29)  # the update: another file, still old enough to be kept
        page.goto("about:blank")
        page.goto(url)
        expect(page.locator("html")).to_have_attribute("data-v", "2")
        page.get_by_role("button", name="Réglages").click()
        expect(page.get_by_role("heading", name="Réglages")).to_be_visible()
    finally:
        next(server, None)
