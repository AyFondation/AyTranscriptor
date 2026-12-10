"""
version: 5
path: tests/ui/test_speakers.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-420, TR-FUN-430, TR-FUN-440, TR-FUN-450, TR-FUN-460, TR-FUN-470,
  TR-FUN-480, TR-FUN-490, TR-FUN-320
Description: identifying speakers in the editor — renaming, merging by name, listening to a
             voice, adding and removing people, reassigning whole bubbles or selected words,
             confirmation messages.
"""

import pytest
from playwright.sync_api import Locator, Page, expect

from tests.ui.editor import (
    WORDS,
    bubble_speakers,
    bubble_texts,
    chip,
    chip_names,
    clock,
    clock_text,
    longest,
    open_example,
    passages,
    rename,
    select_words,
    tick,
    toast,
    word,
)

pytestmark = pytest.mark.functional


def name_field(page: Page, name: str) -> Locator:
    return page.locator(f'.chip .nm input[value="{name}"]')


@pytest.mark.req("TR-FUN-420.1", "TR-FUN-420.3")
def test_enter_or_leaving_the_field_renames_everywhere_escape_restores(page: Page) -> None:
    open_example(page)
    rename(page, "Voix 1", "Marie")
    assert bubble_speakers(page)[:3] == ["Marie", "Voix 2", "Marie"]
    field = name_field(page, "Voix 2")
    field.fill("Paul")
    page.locator("#tx").click(position={"x": 2, "y": 2})  # leaving the field commits
    assert chip_names(page) == ["Marie", "Paul", "Voix 3", "Voix 4"]
    field = name_field(page, "Voix 3")
    field.fill("Zoé")
    field.press("Escape")
    expect(page.locator(".chip .nm input").nth(2)).to_have_value("Voix 3")
    page.locator("#tx .b .who").first.click()
    expect(page.locator("#pick .po").first).to_contain_text("Marie")


@pytest.mark.req("TR-FUN-420.2")
def test_spaces_are_tidied_and_an_empty_name_restores_the_previous_one(page: Page) -> None:
    open_example(page)
    rename(page, "Voix 1", "  Jean    Paul ")
    assert chip_names(page)[0] == "Jean Paul"
    rename(page, "Jean Paul", "   ")
    assert chip_names(page)[0] == "Jean Paul"


@pytest.mark.req("TR-FUN-430.1", "TR-FUN-430.2")
def test_giving_an_existing_name_merges_the_two_speakers_after_confirmation(page: Page) -> None:
    open_example(page)
    rename(page, "Voix 4", "voix 1")
    dialog = page.get_by_role("dialog")
    expect(dialog.locator("h2")).to_have_text("« Voix 1 » existe déjà")
    expect(dialog).to_contain_text("Est-ce que Voix 4 et Voix 1 sont la même personne ?")
    expect(dialog.get_by_role("button")).to_have_text(["Non", "Oui, c\u2019est la même personne"])
    dialog.get_by_role("button", name="Oui, c\u2019est la même personne").click()
    assert chip_names(page) == ["Voix 1", "Voix 2", "Voix 3"]
    assert passages(page, "Voix 1") == "À nommer · 4 passages"
    expect(page.locator("#tx .w")).to_have_count(WORDS)
    expect(toast(page)).to_have_text("Réunis sous « Voix 1 »Annuler")


@pytest.mark.req("TR-FUN-430.3")
@pytest.mark.parametrize("answer", ["Non", "Escape", "outside"])
def test_refusing_the_merge_changes_nothing(page: Page, answer: str) -> None:
    open_example(page)
    before = page.locator("#tx").inner_html()
    rename(page, "Voix 4", "Voix 1")
    if answer == "Non":
        page.get_by_role("button", name="Non").click()
    elif answer == "Escape":
        page.keyboard.press("Escape")
    else:
        page.locator("#modal").click(position={"x": 3, "y": 3})
    expect(page.locator("#modal")).to_be_hidden()
    assert chip_names(page) == ["Voix 1", "Voix 2", "Voix 3", "Voix 4"]
    assert page.locator("#tx").inner_html() == before


@pytest.mark.req("TR-FUN-440.1", "TR-FUN-440.2")
def test_listening_to_a_voice_plays_its_longest_passage(page: Page) -> None:
    open_example(page)
    voice = chip(page, "Voix 2")
    voice.get_by_role("button", name="Écouter Voix 2").click()
    tick(page, 100)
    assert clock_text(page) == clock(longest("S1")[0])  # longest passage of Voix 2
    expect(voice).to_have_class("chip todo on")
    tick(page, 12_500)
    assert clock_text(page) == clock(longest("S1")[1] + 0.1)
    expect(page.locator("#pbtn")).to_have_attribute("aria-label", "Écouter")
    expect(voice).to_have_class("chip todo")
    voice.get_by_role("button", name="Écouter Voix 2").click()
    tick(page, 1000)
    voice.get_by_role("button", name="Écouter Voix 2").click()  # pressed again: stops
    expect(voice).to_have_class("chip todo")
    expect(page.locator("#pbtn")).to_have_attribute("aria-label", "Écouter")


@pytest.mark.req("TR-FUN-440.3", "TR-FUN-460.1", "TR-FUN-460.2")
def test_an_empty_person_has_no_listen_button_and_can_be_removed(page: Page) -> None:
    open_example(page)
    page.get_by_role("button", name="+ Ajouter une personne").click()
    empty = chip(page, "Voix 5")
    expect(empty.locator(".listen")).to_have_count(0)
    expect(page.locator(".chip .rm")).to_have_count(1)
    empty.get_by_role("button", name="Retirer Voix 5").click()
    assert chip_names(page) == ["Voix 1", "Voix 2", "Voix 3", "Voix 4"]
    expect(toast(page)).to_have_text("Personne retiréeAnnuler")
    assert set(bubble_speakers(page)) <= set(chip_names(page))


@pytest.mark.req("TR-FUN-450.1", "TR-FUN-450.2", "TR-FUN-450.3")
def test_a_new_person_takes_the_first_free_number_a_free_colour_and_the_focus(
    page: Page,
) -> None:
    open_example(page)
    rename(page, "Voix 2", "Paul")
    page.get_by_role("button", name="+ Ajouter une personne").click()
    assert chip_names(page)[-1] == "Voix 2"
    colours = page.locator(".chip").evaluate_all(
        "cs => cs.map(c => c.style.getPropertyValue('--c'))"
    )
    assert colours[-1] not in colours[:-1]
    focused = page.evaluate(
        "() => [document.activeElement.value, document.activeElement.selectionStart,"
        " document.activeElement.selectionEnd]"
    )
    assert focused == ["Voix 2", 0, len("Voix 2")]


@pytest.mark.req("TR-FUN-470.1")
def test_the_picker_lists_everyone_marks_the_current_speaker_and_offers_someone_else(
    page: Page,
) -> None:
    open_example(page)
    page.locator("#tx .b .who").nth(1).click()
    picker = page.locator("#pick")
    expect(picker.locator("h3")).to_have_text("Qui parle ici ?")
    expect(picker.locator(".po")).to_have_text(
        [
            "1Voix 11",
            "2Voix 2 (maintenant)2",
            "3Voix 33",
            "4Voix 44",
            "+Quelqu\u2019un d\u2019autre",
        ]
    )


@pytest.mark.req("TR-FUN-470.2")
@pytest.mark.parametrize("how", ["click", "key"])
def test_choosing_a_speaker_reassigns_exactly_the_bubble(page: Page, how: str) -> None:
    open_example(page)
    page.locator("#tx .b .who").nth(3).click()  # «Voix 3», words 48-63
    if how == "click":
        page.locator("#pick").get_by_role("button", name="Voix 4").click()
    else:
        page.keyboard.press("4")
    # the bubble joins the next one, already «Voix 4»: one bubble less
    assert bubble_speakers(page)[2:5] == ["Voix 1", "Voix 4", "Voix 2"]
    expect(page.locator("#tx .b")).to_have_count(10)
    assert passages(page, "Voix 3") == "À nommer · 3 passages"
    expect(page.locator("#tx .w")).to_have_count(WORDS)


@pytest.mark.req("TR-FUN-470.3")
def test_someone_else_creates_a_person_for_the_bubble(page: Page) -> None:
    open_example(page)
    page.locator("#tx .b .who").nth(2).click()
    page.locator("#pick").get_by_role("button", name="Quelqu\u2019un d\u2019autre").click()
    assert bubble_speakers(page)[2] == "Voix 5"
    expect(name_field(page, "Voix 5")).to_be_focused()


@pytest.mark.req("TR-FUN-470.4")
@pytest.mark.parametrize("how", ["Escape", "outside", "scroll"])
def test_the_picker_closes_without_change(page: Page, how: str) -> None:
    open_example(page)
    page.locator("#tx .b .who").nth(1).click()
    expect(page.locator("#pick")).to_be_visible()
    if how == "Escape":
        page.keyboard.press("Escape")
    elif how == "outside":
        page.locator("#demonote").click()
    else:
        page.mouse.wheel(0, 200)
    expect(page.locator("#pick")).to_be_hidden()
    assert bubble_speakers(page)[1] == "Voix 2"


@pytest.mark.req("TR-FUN-480.1", "TR-FUN-480.2", "TR-FUN-490.1")
def test_selected_words_change_speaker_and_split_the_bubble(page: Page) -> None:
    open_example(page)
    select_words(page, 20, 22)
    page.locator("#pick").get_by_role("button", name="Voix 4").click()
    assert bubble_speakers(page)[:5] == ["Voix 1", "Voix 2", "Voix 4", "Voix 2", "Voix 1"]
    assert bubble_texts(page)[2] == "notre côté les"
    assert bubble_texts(page)[1] == "Oui, alors de"
    expect(toast(page)).to_have_text("3 mots pour Voix 4Annuler")
    tick(page, 4900)
    expect(toast(page)).to_be_visible()
    tick(page, 200)
    expect(toast(page)).to_be_hidden()


@pytest.mark.req("TR-FUN-480.3", "TR-FUN-490.1")
def test_the_picker_title_counts_the_selected_words(page: Page) -> None:
    open_example(page)
    select_words(page, 20, 20)
    expect(page.locator("#pick h3")).to_have_text("Qui a dit ce mot ?")
    expect(page.locator("#pick").get_by_role("button", name="Corriger ces mots")).to_be_visible()
    page.keyboard.press("1")
    expect(toast(page)).to_have_text("1 mot pour Voix 1Annuler")
    select_words(page, 30, 34)
    expect(page.locator("#pick h3")).to_have_text("Qui a dit ces 5 mots ?")


@pytest.mark.req("TR-FUN-480.4")
def test_a_selection_over_several_bubbles_reassigns_every_selected_word(page: Page) -> None:
    open_example(page)
    select_words(page, 15, 18)  # end of bubble 1, start of bubble 2
    page.locator("#pick").get_by_role("button", name="Voix 3").click()
    assert bubble_speakers(page)[:4] == ["Voix 1", "Voix 3", "Voix 2", "Voix 1"]
    assert bubble_texts(page)[1] == "ce matin. Oui, alors"


@pytest.mark.req("TR-FUN-490.2")
def test_cancel_in_the_message_undoes_the_reassignment(page: Page) -> None:
    open_example(page)
    before = page.locator("#tx").inner_html()
    select_words(page, 20, 22)
    page.locator("#pick").get_by_role("button", name="Voix 4").click()
    toast(page).get_by_role("button", name="Annuler").click()
    assert page.locator("#tx").inner_html() == before
    expect(toast(page)).to_have_text("C\u2019est annulé")
    expect(word(page, 20)).to_have_text("notre")


def colours(page: Page) -> dict[str, str]:
    """Colour of each person of the people bar, by name."""
    found: dict[str, str] = page.evaluate(
        """Object.fromEntries([...document.querySelectorAll('.chip')].map(c =>
            [c.querySelector('.nm input').value, c.style.getPropertyValue('--c')]))"""
    )
    return found


@pytest.mark.req("TR-FUN-320.2")
def test_a_speaker_keeps_its_colour_when_others_are_added_removed_or_merged(page: Page) -> None:
    open_example(page)
    before = colours(page)
    page.get_by_role("button", name="+ Ajouter une personne").click()
    rename(page, "Voix 4", "voix 1")
    page.get_by_role("dialog").get_by_role(
        "button", name="Oui, c\u2019est la même personne"
    ).click()
    page.locator(".chip").filter(has=page.locator('input[value="Voix 5"]')).get_by_role(
        "button", name="Retirer Voix 5"
    ).click()
    after = colours(page)
    assert after == {name: before[name] for name in ("Voix 1", "Voix 2", "Voix 3")}
