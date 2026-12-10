"""
version: 5
path: tests/ui/test_review.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-300, TR-FUN-310, TR-FUN-320, TR-FUN-330, TR-FUN-340, TR-FUN-360,
  TR-FUN-410
Description: the editor shows the transcript — every word once, bubbles and their headers,
             speaker colours, overlap zones, uncertain and corrected words, header, people bar.
"""

import re

import pytest
from playwright.sync_api import Page, Route, expect

from tests.ui.editor import (
    LOW,
    START,
    WORDS,
    ZONE,
    bubble_speakers,
    chip,
    clock,
    minutes,
    open_example,
    passages,
    rename,
    select_words,
    tick,
    word,
)

pytestmark = pytest.mark.functional

PALETTE = ["#2563eb", "#e8590c", "#16a34a", "#c026d3", "#0d9488", "#b45309", "#dc2626", "#4f46e5"]
EXAMPLE_BUBBLES = [
    "Voix 1", "Voix 2", "Voix 1", "Voix 3", "Voix 4", "Voix 2", "Voix 3",
    "Voix 3", "Voix 2", "Voix 4", "Voix 3",
]  # fmt: skip


@pytest.mark.req("TR-FUN-300.1")
def test_every_word_appears_once_in_chronological_order(page: Page) -> None:
    open_example(page)
    ids = [int(i) for i in page.locator("#tx .w").evaluate_all("ws => ws.map(w => w.dataset.id)")]
    assert ids == list(range(WORDS))


@pytest.mark.req("TR-FUN-310.1")
def test_a_bubble_starts_at_each_speaker_change_and_at_overlap_zones(page: Page) -> None:
    open_example(page)
    assert bubble_speakers(page) == EXAMPLE_BUBBLES
    select_words(page, 20, 22)  # inside the second bubble
    page.locator("#pick").get_by_role("button", name="Voix 4").click()
    assert bubble_speakers(page)[:5] == ["Voix 1", "Voix 2", "Voix 4", "Voix 2", "Voix 1"]


@pytest.mark.req("TR-FUN-310.2")
def test_the_bubble_header_shows_avatar_name_and_start_time(page: Page) -> None:
    open_example(page)
    first = page.locator("#tx .b").first
    expect(first.locator(".who .av")).to_have_text("1")
    expect(first.locator(".who")).to_contain_text("Voix 1▾")
    expect(first.locator("time")).to_have_text("0:00")
    expect(page.locator("#tx .b time").nth(1)).to_have_text(minutes(START[17]))
    rename(page, "Voix 1", "marie")
    expect(first.locator(".who .av")).to_have_text("M")


@pytest.mark.req("TR-FUN-320.1")
def test_speakers_get_different_palette_colours(page: Page) -> None:
    open_example(page)
    for _ in range(4):
        page.get_by_role("button", name="+ Ajouter une personne").click()
    colours = page.locator(".chip").evaluate_all(
        "cs => cs.map(c => c.style.getPropertyValue('--c'))"
    )
    assert colours == PALETTE


@pytest.mark.req("TR-FUN-330.1", "TR-FUN-330.2")
def test_an_overlap_zone_groups_its_words_by_speaker_and_can_be_replayed(page: Page) -> None:
    open_example(page)
    zone = page.locator("#tx .duo")
    expect(zone.locator(".duoh")).to_have_text(
        "Ici, plusieurs personnes parlent en même temps. Écoute pour vérifier."
    )
    expect(zone.locator(".b p")).to_have_text(["Deux semaines je pense.", "Non, plutôt trois."])
    expect(zone.locator(".b .who")).to_contain_text(["Voix 2", "Voix 3"])
    zone.get_by_role("button", name="Réécouter ce passage").click()
    expect(page.locator("#clock")).to_have_text(clock(ZONE[0]))
    expect(page.locator("#pbtn")).to_have_attribute("aria-label", "Pause")


@pytest.mark.req("TR-FUN-340.1", "TR-FUN-340.2")
def test_uncertain_words_are_marked_until_corrected(page: Page) -> None:
    open_example(page)
    expect(page.locator("#tx .w.low")).to_have_text(list(LOW))
    sensor = word(page, LOW["capteur"])
    expect(sensor).to_have_attribute("title", "Mot pas sûr : double-clic pour corriger")
    sensor.dblclick()
    page.locator("#fix").fill("capteur")  # unchanged text: no correction
    page.get_by_role("button", name="Valider").click()
    expect(sensor).to_have_class(re.compile(r"\bw low\b"))
    sensor.dblclick()
    page.locator("#fix").fill("compteur")
    page.get_by_role("button", name="Valider").click()
    corrected = page.locator("#tx .w.fx")
    expect(corrected).to_have_text("compteur")
    expect(corrected).to_have_attribute("title", "Corrigé par toi")
    expect(page.locator("#tx .w.low")).to_have_count(3)


@pytest.mark.req("TR-FUN-360.1", "TR-FUN-360.3")
def test_the_header_shows_the_file_and_undo_only_when_possible(page: Page) -> None:
    open_example(page)
    expect(page.locator("#place")).to_have_text("exemple-reunion.m4a")
    undo = page.locator("#undo")
    expect(undo).to_be_disabled()
    rename(page, "Voix 1", "Marie")
    expect(undo).to_be_enabled()
    undo.click()
    expect(undo).to_be_disabled()


@pytest.mark.req("TR-FUN-410.1")
def test_the_people_bar_counts_the_passages_of_each_speaker(page: Page) -> None:
    open_example(page)
    assert [passages(page, f"Voix {n}") for n in range(1, 5)] == [
        "À nommer · 2 passages",
        "À nommer · 3 passages",
        "À nommer · 4 passages",
        "À nommer · 2 passages",
    ]
    page.get_by_role("button", name="+ Ajouter une personne").click()
    expect(chip(page, "Voix 5").locator("small")).to_have_text("À nommer · 0 passage")
    select_words(page, 20, 20)
    page.locator("#pick").get_by_role("button", name="Voix 5").click()
    tick(page)
    expect(chip(page, "Voix 5").locator("small")).to_have_text("À nommer · 1 passage")


@pytest.mark.req("TR-FUN-410.2")
def test_default_names_are_flagged_to_be_named(page: Page) -> None:
    open_example(page)
    expect(chip(page, "Voix 1").locator("small b")).to_have_text("À nommer")
    expect(chip(page, "Voix 1")).to_have_class("chip todo")
    rename(page, "Voix 1", "Marie")
    expect(chip(page, "Marie").locator("small")).to_have_text("2 passages")


@pytest.mark.req("TR-FUN-330.3")
def test_an_overlap_zone_has_a_dashed_orange_border(page: Page) -> None:
    open_example(page)
    zone = page.locator("#tx .duo")
    expect(zone).to_have_css("border-top-style", "dashed")
    expect(zone).to_have_css("border-top-color", "rgb(194, 65, 12)")  # orange (--warn)


@pytest.mark.req("TR-FUN-340.3")
def test_the_threshold_of_uncertain_words_comes_from_the_server(page: Page) -> None:
    def stricter(route: Route) -> None:
        settings = route.fetch().json()
        route.fulfill(json={**settings, "low_confidence": 0.995})

    page.route("**/api/settings", stricter)
    open_example(page)
    marked = page.locator("#tx .w.low").count()
    assert marked > len(LOW)  # more words are uncertain with a stricter server setting


@pytest.mark.req("TR-FUN-410.3")
def test_the_people_bar_stays_visible_while_scrolling(page: Page) -> None:
    page.set_viewport_size({"width": 800, "height": 500})
    open_example(page)
    page.evaluate("scrollTo(0, document.body.scrollHeight)")
    tick(page, 100)
    expect(page.locator("#tx .b").last).to_be_in_viewport()
    expect(page.locator(".people")).to_be_in_viewport()
    box = page.locator(".people").bounding_box()
    assert box is not None and box["y"] == 64  # just under the top bar
