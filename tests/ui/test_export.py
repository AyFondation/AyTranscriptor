"""
version: 4
path: tests/ui/test_export.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-710, TR-FUN-720, TR-FUN-740, TR-FUN-750
Description: the export dialog of the editor — warnings before exporting, formats, preview
             and copy, plain text and subtitle contents (computed in the browser for the
             preview).
"""

import pytest
from playwright.sync_api import BrowserContext, Page, expect

from tests.ui.editor import END, LOW, START, ZONE, minutes, open_example, rename, tick, toast, word

pytestmark = pytest.mark.functional


def srt(seconds: float) -> str:
    """A time of a subtitle cue, `hh:mm:ss,mmm`."""
    ms = round(seconds * 1000)
    return f"{ms // 3_600_000:02d}:{ms // 60_000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def open_export(page: Page) -> None:
    page.get_by_role("button", name="Télécharger").click()


def preview(page: Page, fmt: str) -> str:
    page.get_by_role("button", name=fmt).click()
    return page.locator("#prev").input_value()


def correct(page: Page, word_id: int, text: str) -> None:
    word(page, word_id).dblclick()
    tick(page)  # Enter is bound once the dialog has the focus
    page.locator("#fix").fill(text)
    page.locator("#fix").press("Enter")


@pytest.mark.req("TR-FUN-710.4")
def test_opening_the_dialog_pauses_playback(page: Page) -> None:
    open_example(page)
    page.locator("#pbtn").click()
    expect(page.locator("#pbtn")).to_have_attribute("aria-label", "Pause")
    open_export(page)
    expect(page.locator("#pbtn")).to_have_attribute("aria-label", "Écouter")
    page.locator("#modal").get_by_role("button", name="Fermer").click()
    expect(page.locator("#modal")).to_be_hidden()


@pytest.mark.req("TR-FUN-710.2")
def test_a_text_format_shows_a_read_only_preview_that_can_be_copied(
    page: Page, context: BrowserContext
) -> None:
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    open_example(page)
    open_export(page)
    text = preview(page, "Texte simple")
    expect(page.locator("#prev")).to_have_attribute("readonly", "")
    expect(page.get_by_role("button", name="Texte simple")).to_have_attribute(
        "aria-pressed", "true"
    )
    page.get_by_role("button", name="Copier").click()
    expect(toast(page)).to_have_text("Copié !")
    assert page.evaluate("navigator.clipboard.readText()") == text
    page.keyboard.press("Escape")
    expect(page.locator("#modal")).to_be_hidden()


@pytest.mark.req("TR-FUN-710.2")
def test_without_clipboard_the_preview_is_selected(page: Page) -> None:
    open_example(page)
    page.evaluate(
        "Object.defineProperty(navigator, 'clipboard',"
        " {value: {writeText: () => Promise.reject()}})"
    )
    open_export(page)
    text = preview(page, "Sous-titres")
    page.get_by_role("button", name="Copier").click()
    expect(toast(page)).to_have_text("Texte sélectionné : fais Ctrl+C")
    assert page.evaluate("getSelection().toString() || document.activeElement.value") == text


@pytest.mark.req("TR-FUN-720.1", "TR-FUN-720.2", "TR-FUN-720.3")
def test_the_warning_lists_unnamed_people_and_unchecked_words(page: Page) -> None:
    open_example(page)
    open_export(page)
    expect(page.locator(".warnbox")).to_have_text(
        "Voix 1, Voix 2, Voix 3, Voix 4 n\u2019ont pas encore de nom."
        "4 mots pas sûrs pas encore vérifiés."
        "Tu peux télécharger quand même."
    )
    page.locator("#modal").get_by_role("button", name="Fermer").click()
    for n, name in enumerate(["Marie", "Paul", "Zoé"], start=1):
        rename(page, f"Voix {n}", name)
    for word_id, text in zip(
        list(LOW.values())[:3], ["compteur", "cohérentes", "température"], strict=True
    ):
        correct(page, word_id, text)
    open_export(page)
    expect(page.locator(".warnbox")).to_have_text(
        "Voix 4 n\u2019a pas encore de nom."
        "1 mot pas sûr pas encore vérifié."
        "Tu peux télécharger quand même."
    )
    page.locator("#modal").get_by_role("button", name="Fermer").click()
    rename(page, "Voix 4", "Léa")
    correct(page, LOW["fournisseur,"], "fournisseur")
    open_export(page)
    expect(page.locator(".warnbox")).to_have_count(0)


@pytest.mark.req("TR-FUN-740.1", "TR-FUN-740.2")
def test_plain_text_has_one_line_per_bubble_and_indented_overlap_zones(page: Page) -> None:
    open_example(page)
    rename(page, "Voix 1", "Marie")
    open_export(page)
    blocks = preview(page, "Texte simple").split("\n\n")
    assert blocks[0] == (
        "[0:00] Marie : Bonjour à tous, merci d\u2019être là. "
        "On fait le point sur le projet de l\u2019atelier ce matin."
    )
    assert blocks[5] == (
        f"[{minutes(ZONE[0])}] (en même temps)\n"
        "    Voix 2 : Deux semaines je pense.\n"
        "    Voix 3 : Non, plutôt trois."
    )
    assert len(blocks) == 10


@pytest.mark.req("TR-FUN-750.1", "TR-FUN-750.2")
def test_subtitles_have_numbered_cues_from_first_to_last_word(page: Page) -> None:
    open_example(page)
    open_export(page)
    cues = preview(page, "Sous-titres").split("\n\n")
    assert cues[0].split("\n")[:2] == ["1", f"{srt(START[0])} --> {srt(END[16])}"]
    assert cues[5] == (
        f"6\n{srt(ZONE[0])} --> {srt(ZONE[1])}\n"
        "Voix 2 : Deux semaines je pense.\nVoix 3 : Non, plutôt trois."
    )
    assert cues[9].startswith(f"10\n{srt(START[116])} --> {srt(END[127])}\nVoix 3 : Parfait,")


@pytest.mark.req("TR-FUN-930.2")
def test_keyboard_shortcuts(page: Page) -> None:
    open_example(page)
    page.locator("#demonote").click()
    page.keyboard.press(" ")
    expect(page.locator("#pbtn")).to_have_attribute("aria-label", "Pause")
    page.keyboard.press(" ")
    page.locator("#tx .b .who").first.click()
    page.keyboard.press("2")
    expect(page.locator("#tx .b .who").first).to_contain_text("Voix 2")
    page.keyboard.press("Control+z")
    expect(page.locator("#tx .b .who").first).to_contain_text("Voix 1")
    page.locator("#tx .b .who").first.click()
    page.keyboard.press("Escape")
    expect(page.locator("#pick")).to_be_hidden()
    open_export(page)
    page.keyboard.press("Escape")
    expect(page.locator("#modal")).to_be_hidden()
    tick(page)


@pytest.mark.req("TR-FUN-940.2")
def test_reduced_motion_stops_the_animations(page: Page) -> None:
    page.emulate_media(reduced_motion="reduce")
    page.goto("/")
    page.get_by_role("button", name="Essayer avec un exemple").click()
    names = page.locator("#s-work .wave i").evaluate_all(
        "bars => bars.map(b => getComputedStyle(b).animationName)"
    )
    assert set(names) == {"none"}
    assert page.locator("#drop").evaluate("d => getComputedStyle(d).transitionProperty") in (
        "all",
        "none",
    )
    assert page.locator("#drop").evaluate("d => getComputedStyle(d).transitionDuration") == "0s"
