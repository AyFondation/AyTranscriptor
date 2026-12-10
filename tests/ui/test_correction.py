"""
version: 4
path: tests/ui/test_correction.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-510, TR-FUN-530, TR-FUN-540
Description: correcting the text in the editor — the correction dialog, applying or
             discarding a correction, undo.
"""

import pytest
from playwright.sync_api import Page, expect

from tests.ui.editor import (
    END,
    LOW,
    START,
    WORDS,
    chip_names,
    clock,
    clock_text,
    open_example,
    rename,
    select_words,
    tick,
    toast,
    word,
)

pytestmark = pytest.mark.functional
SENSOR = LOW["capteur"]


def open_correction(page: Page, word_id: int = SENSOR) -> None:
    word(page, word_id).dblclick()
    tick(page, 50)  # the field gets the focus after the dialog is drawn


@pytest.mark.req("TR-FUN-510.1")
def test_the_correction_shows_the_words_selected_and_pauses_playback(page: Page) -> None:
    open_example(page)
    page.locator("#pbtn").click()
    expect(page.locator("#pbtn")).to_have_attribute("aria-label", "Pause")
    open_correction(page)
    expect(page.get_by_role("dialog").locator("h2")).to_have_text("Corriger le texte")
    field = page.locator("#fix")
    expect(field).to_have_value("capteur")
    expect(field).to_be_focused()
    assert page.evaluate(
        "[document.activeElement.selectionStart, document.activeElement.selectionEnd]"
    ) == [0, 7]
    expect(page.locator("#pbtn")).to_have_attribute("aria-label", "Écouter")


@pytest.mark.req("TR-FUN-480.3", "TR-FUN-510.1")
def test_correct_these_words_opens_the_correction_of_the_selection(page: Page) -> None:
    open_example(page)
    select_words(page, 20, 22)
    page.get_by_role("button", name="Corriger ces mots").click()
    tick(page, 50)
    expect(page.locator("#fix")).to_have_value("notre côté les")


@pytest.mark.req("TR-FUN-510.2")
def test_listen_to_this_passage_plays_around_the_words(page: Page) -> None:
    open_example(page)
    open_correction(page)
    page.get_by_role("dialog").get_by_role("button", name="Écouter ce passage").click()
    tick(page, 10)
    assert clock_text(page) == clock(START[SENSOR] - 0.3)
    tick(page, 1500)
    assert clock_text(page) == clock(END[SENSOR] + 0.3)  # stopped 0.3 s after the word
    expect(page.locator("#pbtn")).to_have_attribute("aria-label", "Écouter")


@pytest.mark.req("TR-FUN-510.3", "TR-FUN-530.4")
@pytest.mark.parametrize("how", ["Enter", "Valider"])
def test_enter_or_validate_applies_the_correction(page: Page, how: str) -> None:
    open_example(page)
    open_correction(page)
    page.locator("#fix").fill("compteur")
    if how == "Enter":
        page.locator("#fix").press("Enter")
    else:
        page.get_by_role("button", name="Valider").click()
    expect(page.locator("#modal")).to_be_hidden()
    expect(page.locator("#tx .w.fx")).to_have_text("compteur")
    expect(toast(page)).to_have_text("Texte corrigéAnnuler")


@pytest.mark.req("TR-FUN-510.3")
@pytest.mark.parametrize("how", ["Annuler", "Escape", "outside"])
def test_cancel_escape_or_outside_discards_the_correction(page: Page, how: str) -> None:
    open_example(page)
    open_correction(page)
    page.locator("#fix").fill("compteur")
    if how == "Annuler":
        page.get_by_role("dialog").get_by_role("button", name="Annuler").click()
    elif how == "Escape":
        page.keyboard.press("Escape")
    else:
        page.locator("#modal").click(position={"x": 3, "y": 3})
    expect(page.locator("#modal")).to_be_hidden()
    expect(word(page, SENSOR)).to_have_text("capteur")
    expect(page.locator("#undo")).to_be_disabled()


@pytest.mark.req("TR-FUN-530.2")
def test_new_words_are_sure_corrected_and_keep_the_speaker(page: Page) -> None:
    open_example(page)
    open_correction(page)
    page.locator("#fix").fill("petit compteur")
    page.locator("#fix").press("Enter")
    new = page.locator("#tx .w.fx")
    expect(new).to_have_text(["petit", "compteur"])
    ids = [int(i) for i in new.evaluate_all("ws => ws.map(w => w.dataset.id)")]
    assert min(ids) >= WORDS and len(set(ids)) == 2
    speaker = new.first.evaluate("w => w.closest('.b').querySelector('.who').textContent")
    assert "Voix 2" in speaker


@pytest.mark.req("TR-FUN-530.3")
def test_an_empty_text_deletes_the_words_an_unchanged_one_does_nothing(page: Page) -> None:
    open_example(page)
    open_correction(page)
    page.locator("#fix").press("Enter")  # unchanged
    expect(page.locator("#undo")).to_be_disabled()
    open_correction(page)
    page.locator("#fix").fill("")
    page.locator("#fix").press("Enter")
    expect(page.locator("#tx .w")).to_have_count(WORDS - 1)
    expect(toast(page)).to_have_text("Mots supprimésAnnuler")


@pytest.mark.req("TR-FUN-540.1", "TR-FUN-540.4")
def test_undo_restores_speakers_and_words_exactly(page: Page) -> None:
    open_example(page)
    before = (page.locator("#people").inner_html(), page.locator("#tx").inner_html())
    rename(page, "Voix 4", "Voix 1")
    page.get_by_role("button", name="Oui, c\u2019est la même personne").click()
    assert chip_names(page) == ["Voix 1", "Voix 2", "Voix 3"]
    page.locator("#undo").click()
    assert (page.locator("#people").inner_html(), page.locator("#tx").inner_html()) == before
    expect(toast(page)).to_have_text("C\u2019est annulé")


@pytest.mark.req("TR-FUN-540.2")
def test_edits_are_undone_in_reverse_order(page: Page) -> None:
    open_example(page)
    for n in range(1, 4):
        rename(page, f"Voix {n}", f"Nom {n}")
    for n in range(3, 0, -1):
        assert chip_names(page)[n - 1] == f"Nom {n}"
        page.keyboard.press("Control+z")
        assert chip_names(page)[n - 1] == f"Voix {n}"
    expect(page.locator("#undo")).to_be_disabled()


@pytest.mark.req("TR-FUN-540.3")
def test_ctrl_z_in_a_text_field_does_not_undo_an_edit(page: Page) -> None:
    open_example(page)
    rename(page, "Voix 1", "Marie")
    field = page.locator(".chip .nm input").nth(1)
    field.click()
    field.press("Control+z")
    assert chip_names(page)[0] == "Marie"
    expect(page.locator("#undo")).to_be_enabled()
