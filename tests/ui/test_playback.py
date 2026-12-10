"""
version: 6
path: tests/ui/test_playback.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-610, TR-FUN-620, TR-FUN-630, TR-FUN-640, TR-FUN-650, TR-FUN-660,
  TR-FUN-670
Description: the player of the editor — timeline, play head and clock, moving in the
             recording, speed, playing from a word or a bubble, following the spoken word,
             keyboard playback, stopping a passage or chaining the next ones. The sound of the
             example follows the fake clock of the tests (FAKE_AUDIO); its times come from
             example.json.
"""

import math
import re
from typing import Literal

import pytest
from playwright.sync_api import Locator, Page, expect

from tests.ui.editor import (
    DURATION,
    PROCESSING_MS,
    START,
    chip,
    clock,
    clock_text,
    longest,
    open_example,
    select_words,
    tick,
    word,
)

pytestmark = pytest.mark.functional

LAST_BUBBLE = 116  # id of the first word of the last bubble
STEP = 5  # seconds moved by one ArrowRight on the timeline


def seek(page: Page, presses: int) -> None:
    """Move the play head `presses` steps of 5 s from the start, with the keyboard."""
    page.locator("#tl").focus()
    for _ in range(presses):
        page.keyboard.press("ArrowRight")


def playing(page: Page) -> bool:
    return page.locator("#pbtn").get_attribute("aria-label") == "Pause"


@pytest.mark.req("TR-FUN-610.1")
def test_the_timeline_has_one_segment_per_bubble_stacked_in_overlap_zones(page: Page) -> None:
    open_example(page)
    segments = page.locator("#tlsegs span")
    expect(segments).to_have_count(11)
    expect(page.locator("#tlsegs span.hi")).to_have_count(1)
    expect(page.locator("#tlsegs span.lo")).to_have_count(1)
    colours = segments.evaluate_all("s => s.map(x => x.style.getPropertyValue('--c'))")
    bubbles = page.locator("#tx .b").evaluate_all(
        "b => b.map(x => x.style.getPropertyValue('--c'))"
    )
    assert colours == bubbles


@pytest.mark.req("TR-FUN-610.2")
def test_the_play_head_and_clock_follow_playback(page: Page) -> None:
    open_example(page)
    assert clock_text(page) == clock(0)
    page.locator("#pbtn").click()
    tick(page, 3100)
    assert clock_text(page) == clock(3.1)
    left = page.locator("#ph").evaluate("p => parseFloat(p.style.left)")
    assert left == pytest.approx(3.1 / DURATION * 100, abs=0.15)


@pytest.mark.req("TR-FUN-610.3")
def test_playback_stops_at_the_end_and_restarts_from_zero(page: Page) -> None:
    open_example(page)
    presses = math.floor((DURATION - 0.5) / STEP)  # the last step before the end
    seek(page, presses)
    page.locator("#pbtn").click()
    tick(page, round((DURATION - presses * STEP) * 1000) + 500)  # past the end
    assert clock_text(page) == clock(DURATION)
    assert not playing(page)
    page.locator("#pbtn").click()
    tick(page, 1100)
    assert clock_text(page) == clock(1.1)


@pytest.mark.req("TR-FUN-620.1")
def test_a_click_on_the_timeline_plays_from_there(page: Page) -> None:
    open_example(page)
    box = page.locator("#tl").bounding_box()
    assert box is not None
    page.locator("#tl").click(position={"x": box["width"] / 2, "y": 5})
    tick(page, 10)
    assert clock_text(page) == clock(DURATION / 2)
    assert playing(page)


@pytest.mark.req("TR-FUN-620.2", "TR-FUN-620.3")
def test_arrows_move_five_seconds_on_the_accessible_slider(page: Page) -> None:
    open_example(page)
    slider = page.get_by_role("slider", name="Position dans l'enregistrement")
    expect(slider).to_have_attribute("aria-valuemax", str(round(DURATION)))
    slider.focus()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    assert clock_text(page) == clock(10)
    expect(slider).to_have_attribute("aria-valuenow", "10")
    page.keyboard.press("ArrowLeft")
    assert clock_text(page) == clock(5)
    for _ in range(3):
        page.keyboard.press("ArrowLeft")
    expect(slider).to_have_attribute("aria-valuenow", "0")


@pytest.mark.req("TR-FUN-630.1", "TR-FUN-630.2")
def test_speed_cycles_with_a_decimal_comma_and_applies_to_playback(page: Page) -> None:
    open_example(page)
    speed = page.locator("#spd")
    labels = []
    for _ in range(4):
        speed.click()
        labels.append(speed.inner_text())
    assert labels == ["1,25\u00d7", "1,5\u00d7", "0,75\u00d7", "1\u00d7"]
    speed.click()
    speed.click()  # 1.5x
    page.locator("#pbtn").click()
    tick(page, 2100)
    assert clock_text(page) == clock(2.1 * 1.5)
    page.locator("#pbtn").click()
    chip(page, "Voix 1").get_by_role("button", name="Écouter Voix 1").click()
    tick(page, 2100)  # from the start of the longest passage of Voix 1
    assert clock_text(page) == clock(longest("S0")[0] + 2.1 * 1.5)


@pytest.mark.req("TR-FUN-640.1", "TR-FUN-650.1")
def test_a_click_on_a_word_plays_from_it_and_highlights_it(page: Page) -> None:
    open_example(page)
    word(page, 42).click()  # «Quel»
    tick(page, 10)
    assert clock_text(page) == clock(START[42])
    assert playing(page)
    expect(page.locator("#tx .w.now")).to_have_count(1)
    expect(word(page, 42)).to_have_class("w now")


@pytest.mark.req("TR-FUN-640.2")
def test_a_click_ending_a_selection_does_not_play(page: Page) -> None:
    open_example(page)
    select_words(page, 20, 22)
    word(page, 22).dispatch_event("click")
    tick(page, 10)
    assert not playing(page)
    assert clock_text(page) == clock(0)


@pytest.mark.req("TR-FUN-640.3")
def test_the_bubble_play_button_plays_from_its_start(page: Page) -> None:
    open_example(page)
    page.locator("#tx .b").nth(3).get_by_role("button", name="Écouter à partir d\u2019ici").click()
    tick(page, 10)
    assert clock_text(page) == clock(START[48])  # the fourth bubble starts at word 48


@pytest.mark.req("TR-FUN-650.2")
def test_the_spoken_word_is_scrolled_into_view_unless_the_user_just_scrolled(
    page: Page,
) -> None:
    page.add_init_script(SCROLLS)
    page.set_viewport_size({"width": 800, "height": 500})
    open_example(page)
    seek(page, int(START[LAST_BUBBLE] // STEP))  # just before the last bubble
    page.evaluate("scrollTo(0, 0)")
    page.evaluate("dispatchEvent(new WheelEvent('wheel'))")  # the user scrolls…
    page.locator("#pbtn").click()
    tick(page, 1000)
    assert page.evaluate("window.scrolls") == []  # …so the page stays put
    page.locator("#pbtn").click()
    tick(page, 2600)  # more than 2.5 s since the user's scroll
    page.locator("#pbtn").click()
    for _ in range(30):  # until the next word starts
        tick(page, 100)
        if page.evaluate("window.scrolls.length"):
            break
    expect(page.locator("#tx .w.now").last).to_be_in_viewport()


@pytest.mark.req("TR-FUN-660.1")
def test_space_toggles_playback_outside_fields_and_buttons(page: Page) -> None:
    open_example(page)
    page.locator("#demonote").click()
    page.keyboard.press(" ")
    assert playing(page)
    page.keyboard.press(" ")
    assert not playing(page)
    page.locator(".chip .nm input").first.focus()
    page.keyboard.press(" ")
    assert not playing(page)


@pytest.mark.req("TR-FUN-660.2")
def test_space_while_listening_to_a_voice_switches_to_normal_playback(page: Page) -> None:
    open_example(page)
    voice = chip(page, "Voix 2")
    voice.get_by_role("button", name="Écouter Voix 2").click()
    page.locator("#demonote").click()
    page.keyboard.press(" ")
    expect(voice).to_have_class("chip todo")
    assert not playing(page)
    page.keyboard.press(" ")
    tick(page, 15_000)  # no longer stopped at the end of the voice's passage
    assert clock_text(page) == clock(longest("S1")[0] + 15)


def bubble(page: Page, n: int) -> Locator:
    return page.locator("#tx > .b").nth(n)


def end_of(page: Page, n: int) -> float:
    return float(bubble(page, n).locator(".bh .from").get_attribute("data-end") or 0)


def seconds(page: Page) -> int:
    minutes, secs = clock_text(page).split(" / ")[0].split(":")
    return int(minutes) * 60 + int(secs)


@pytest.mark.req("TR-FUN-670.1")
def test_the_bubble_played_shows_a_stop_button_that_stops(page: Page) -> None:
    open_example(page)
    third = bubble(page, 3)
    third.get_by_role("button", name="Écouter à partir d\u2019ici").click()
    tick(page, 200)
    expect(third).to_have_class(re.compile(r"\bplaying\b"))
    stop = third.get_by_role("button", name="Arrêter la lecture")
    expect(stop).to_be_visible()
    expect(page.locator("#tx .playing")).to_have_count(1)
    stop.click()
    assert not playing(page)
    expect(third).not_to_have_class(re.compile(r"\bplaying\b"))
    expect(third.get_by_role("button", name="Écouter à partir d\u2019ici")).to_be_visible()


@pytest.mark.req("TR-FUN-670.2")
def test_the_play_button_shows_a_word_and_stops_in_one_press(page: Page) -> None:
    open_example(page)
    button = page.locator("#pbtn")
    expect(button).to_have_text("Écouter")
    box = button.bounding_box()
    assert box is not None and box["height"] >= 44
    button.click()
    expect(button).to_have_text("Pause")
    tick(page, 500)
    button.click()
    assert not playing(page)
    expect(button).to_have_text("Écouter")


@pytest.mark.req("TR-FUN-670.3")
def test_a_passage_stops_at_its_end_unless_passages_are_chained(page: Page) -> None:
    open_example(page)
    switch = page.get_by_role("switch", name="Enchaîner les passages")
    expect(switch).to_have_attribute("aria-checked", "false")  # off by default
    end = end_of(page, 3)
    bubble(page, 3).locator(".bh .from").click()
    tick(page, 15_000)
    assert not playing(page)
    assert seconds(page) == int(end + 0.05)
    word(page, 42).click()  # in bubble 2: stops at its end too
    tick(page, 15_000)
    assert not playing(page)
    assert seconds(page) == int(end_of(page, 2) + 0.05)
    page.locator("#tx > .duo .duoh .from").click()  # the overlap zone
    zone_end = float(page.locator("#tx > .duo .duoh .from").get_attribute("data-end") or 0)
    tick(page, 15_000)
    assert not playing(page)
    assert seconds(page) == int(zone_end + 0.05)
    switch.click()
    expect(switch).to_have_attribute("aria-checked", "true")
    bubble(page, 3).locator(".bh .from").click()
    tick(page, 15_000)
    assert playing(page)
    assert seconds(page) > end + 5


@pytest.mark.req("TR-FUN-670.3")
def test_the_player_and_the_timeline_always_play_on(page: Page) -> None:
    open_example(page)
    page.locator("#pbtn").click()
    tick(page, int(end_of(page, 0) * 1000) + 3000)
    assert playing(page)
    page.locator("#pbtn").click()
    box = page.locator("#tl").bounding_box()
    assert box is not None
    page.locator("#tl").click(position={"x": 2, "y": 5})
    tick(page, int(end_of(page, 0) * 1000) + 3000)
    assert playing(page)


@pytest.mark.req("TR-FUN-670.4")
def test_the_chaining_switch_is_kept_after_a_reload(page: Page) -> None:
    open_example(page)
    page.get_by_role("switch", name="Enchaîner les passages").click()
    switch = page.locator("#chain")  # the player is hidden while the example starts again
    page.reload()
    expect(switch).to_have_attribute("aria-checked", "true")
    tick(page, PROCESSING_MS)
    switch.click()
    page.reload()
    expect(switch).to_have_attribute("aria-checked", "false")


SCROLLS = """
window.scrolls = [];
const scroll = Element.prototype.scrollIntoView;
Element.prototype.scrollIntoView = function (options) {
    window.scrolls.push(options && options.behavior);
    return scroll.call(this, options);
};
"""


@pytest.mark.req("TR-FUN-650.3")
@pytest.mark.parametrize(("motion", "behaviour"), [("reduce", "auto"), ("no-preference", "smooth")])
def test_following_the_spoken_word_scrolls_at_once_when_motion_is_reduced(
    page: Page, motion: Literal["reduce", "no-preference"], behaviour: str
) -> None:
    page.emulate_media(reduced_motion=motion)
    page.add_init_script(SCROLLS)
    page.set_viewport_size({"width": 800, "height": 500})
    open_example(page)
    seek(page, math.ceil(START[LAST_BUBBLE] / STEP))  # in the last bubble, out of view
    page.evaluate("scrollTo(0, 0)")
    page.locator("#pbtn").click()
    tick(page, 500)
    expect(page.locator("#tx .w.now").last).to_be_in_viewport()
    scrolls = page.evaluate("window.scrolls")
    assert scrolls and set(scrolls) == {behaviour}
