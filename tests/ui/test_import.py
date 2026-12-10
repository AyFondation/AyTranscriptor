"""
version: 2
path: tests/ui/test_import.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-110, TR-FUN-120, TR-FUN-130, TR-FUN-140
Description: import screen of the UI — choosing a file (drop, picker, keyboard), rejecting
             files that are not recordings, showing the chosen file, number of speakers.
"""

import pytest
from playwright.sync_api import Page, expect

from tests.ui.editor import drop_file, open_example, open_import

pytestmark = pytest.mark.functional


@pytest.mark.req("TR-FUN-110.1")
def test_a_file_dropped_on_the_import_screen_is_taken(page: Page) -> None:
    open_import(page)
    drop_file(page, "reunion.m4a", "audio/mp4")
    expect(page.locator("#pname")).to_have_text("reunion.m4a (0,0 Mo)")


@pytest.mark.req("TR-FUN-110.1")
def test_a_file_dropped_on_the_editor_is_ignored(page: Page) -> None:
    open_example(page)
    drop_file(page, "autre.m4a", "audio/mp4")
    expect(page.locator("#s-edit")).to_be_visible()
    expect(page.locator("#pname")).to_have_text("")
    expect(page.locator("#err")).to_be_hidden()


@pytest.mark.req("TR-FUN-110.2")
@pytest.mark.parametrize("action", ["click", "Enter", " "])
def test_the_drop_zone_opens_the_file_picker_by_click_enter_and_space(
    page: Page, action: str
) -> None:
    open_import(page)
    assert page.locator("#file").get_attribute("accept") == "audio/*,video/*"
    with page.expect_file_chooser(timeout=3000):
        if action == "click":
            page.locator("#drop").click()
        else:
            page.locator("#drop").focus()
            page.keyboard.press(action)


@pytest.mark.req("TR-FUN-110.3")
def test_the_drop_zone_shows_the_drag_over_state(page: Page) -> None:
    open_import(page)
    zone = page.locator("#drop")
    zone.dispatch_event("dragenter")
    expect(zone).to_have_class("drop over")
    zone.dispatch_event("dragleave")
    expect(zone).to_have_class("drop")


@pytest.mark.req("TR-FUN-120.1")
@pytest.mark.parametrize(
    ("name", "mime"),
    [
        ("a.bin", "audio/ogg"),
        ("b.bin", "video/quicktime"),
        *[(f"rec.{ext}", "") for ext in ("mp3", "WAV", "m4a", "ogg", "oga", "opus", "flac")],
        *[(f"rec.{ext}", "") for ext in ("aac", "wma", "mp4", "MOV", "webm", "mkv")],
    ],
)
def test_recordings_are_accepted_by_type_or_extension(page: Page, name: str, mime: str) -> None:
    open_import(page)
    drop_file(page, name, mime)
    expect(page.locator("#err")).to_be_hidden()
    expect(page.get_by_role("button", name="C'est parti")).to_be_enabled()


@pytest.mark.req("TR-FUN-120.2", "TR-FUN-120.4")
def test_another_file_is_refused_until_a_recording_is_chosen(page: Page) -> None:
    open_import(page)
    drop_file(page, "notes.txt", "text/plain")
    expect(page.locator("#err")).to_have_text(
        "« notes.txt » n'est pas un enregistrement. Essaie un fichier mp3, wav ou m4a."
    )
    expect(page.get_by_role("button", name="C'est parti")).to_be_disabled()
    drop_file(page, "reunion.m4a", "audio/mp4")
    expect(page.locator("#err")).to_be_hidden()


@pytest.mark.req("TR-FUN-130.1", "TR-FUN-130.2")
def test_the_chosen_file_is_shown_with_its_size_and_enables_the_start(page: Page) -> None:
    open_import(page)
    start = page.get_by_role("button", name="C'est parti")
    expect(start).to_be_disabled()
    drop_file(page, "reunion.m4a", "audio/mp4", size=13_002_342)
    expect(page.locator("#pname")).to_have_text("reunion.m4a (12,4 Mo)")
    expect(start).to_be_enabled()
    expect(start).to_be_focused()


@pytest.mark.req("TR-FUN-130.3")
def test_change_opens_the_picker_and_the_new_file_replaces_the_old_one(page: Page) -> None:
    open_import(page)
    drop_file(page, "premier.m4a", "audio/mp4")
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name="Changer").click()
    chooser.value.set_files({"name": "second.wav", "mimeType": "audio/wav", "buffer": b"\0"})
    expect(page.locator("#pname")).to_have_text("second.wav (0,0 Mo)")


@pytest.mark.req("TR-FUN-140.1")
def test_exactly_one_speaker_count_is_selected_default_unknown(page: Page) -> None:
    open_import(page)
    options = page.locator(".opt")
    expect(options.filter(has_text="Je ne sais pas")).to_have_attribute("aria-pressed", "true")
    options.filter(has_text="3").click()
    pressed = [o.inner_text() for o in options.all() if o.get_attribute("aria-pressed") == "true"]
    assert pressed == ["3"]
