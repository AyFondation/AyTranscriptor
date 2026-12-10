"""
version: 4
path: tests/ui/test_example_and_progress.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-160, TR-FUN-190, TR-FUN-210, TR-FUN-350
Description: the example recording, the progress screen shown while it is prepared, and the
             first-use tips of the editor; the example's own sound, served with the UI, asked
             for only when played and played by the browser.
"""

import time

import pytest
from playwright.sync_api import Page, expect

from tests.ui.editor import open_example, open_import, tick

pytestmark = pytest.mark.functional

STEPS = [
    "Je prépare le fichier",
    "J\u2019écoute et j\u2019écris ce qui est dit",
    "Je reconnais les différentes voix",
    "Je repère quand plusieurs personnes parlent en même temps",
    "Je mets tout en forme",
]


@pytest.mark.req("TR-FUN-210.1", "TR-FUN-210.4")
def test_the_progress_screen_lists_the_steps_in_order_and_says_the_user_can_wait(
    page: Page,
) -> None:
    open_import(page)
    page.get_by_role("button", name="Essayer avec un exemple").click()
    expect(page.locator("#s-work")).to_be_visible()
    expect(page.locator("#steps li")).to_have_text(STEPS)
    expect(
        page.get_by_text(
            "Tu peux faire autre chose : la page affichera le texte dès que c'est prêt."
        )
    ).to_be_visible()
    tick(page, 800)
    expect(page.locator("#steps li.done")).to_have_count(1)
    expect(page.locator("#steps li.cur")).to_have_text(STEPS[1])


@pytest.mark.req("TR-FUN-160.1")
def test_the_example_opens_in_the_editor_with_its_challenge(page: Page) -> None:
    open_example(page)
    expect(page.locator("#demonote")).to_have_text(
        "Exemple fictif. Petit défi : « Voix 4 » est en fait la même personne que « Voix 1 », "
        "et la fin du dernier passage n'est pas dite par la bonne personne."
    )
    expect(page.locator("#place")).to_have_text("exemple-reunion.m4a")


@pytest.mark.req("TR-FUN-160.2")
def test_the_example_has_an_overlap_zone_and_uncertain_words(page: Page) -> None:
    open_example(page)
    expect(page.locator("#tx .duo")).to_have_count(1)
    expect(page.locator("#tx .w.low")).to_have_count(4)


@pytest.mark.req("TR-FUN-160.3")
def test_opening_the_example_makes_no_request(page: Page, requests_made: list[str]) -> None:
    open_import(page, sound=True)
    page.wait_for_load_state("networkidle")
    before = len(requests_made)
    page.get_by_role("button", name="Essayer avec un exemple").click()
    tick(page, 6000)
    expect(page.locator("#s-edit")).to_be_visible()
    assert requests_made[before:] == []


SOUNDS = """
window.__sounds = [];
const play = HTMLMediaElement.prototype.play;
HTMLMediaElement.prototype.play = function () {
  window.__sounds.push(this);
  return play.call(this);
};
"""


@pytest.mark.req("TR-FUN-160.4", "TR-FUN-190.1")
@pytest.mark.parametrize(("language", "file"), [("fr", "fr.ogg"), ("en", "en.ogg")])
def test_the_example_plays_its_own_sound(page: Page, language: str, file: str) -> None:
    page.add_init_script(f"localStorage.setItem('transcripteur-language', '{language}');{SOUNDS}")
    open_import(page, sound=True)
    page.locator("#demo").click()
    tick(page, 6000)
    expect(page.locator("#s-edit")).to_be_visible()
    shown = page.locator("#clock").inner_text().split(" / ")[1]
    with page.expect_response(lambda r: r.url.endswith(f"/example/{file}")) as answer:
        page.locator("#pbtn").click()
    assert answer.value.status in (200, 206)
    deadline = time.monotonic() + 10
    state: dict[str, float] = {}
    while time.monotonic() < deadline:  # the sound decodes in real time, beside the fake clock
        state = page.evaluate(
            "() => { const a = window.__sounds.at(-1);"
            " return {ready: a.readyState, duration: a.duration || 0, error: a.error ? 1 : 0}; }"
        )
        if state["ready"] >= 1 or state["error"]:
            break
        time.sleep(0.1)
    assert state["error"] == 0 and state["ready"] >= 1
    minutes, seconds = shown.split(":")
    assert int(state["duration"]) == int(minutes) * 60 + int(seconds)


@pytest.mark.req("TR-FUN-350.1", "TR-FUN-350.2")
def test_the_tips_stay_until_understood_and_never_come_back(page: Page) -> None:
    open_example(page)
    tips = page.locator("#tip")
    expect(tips).to_be_visible()
    page.get_by_role("button", name="Fermer").click()
    page.get_by_role("button", name="Essayer avec un exemple").click()
    tick(page, 6000)
    expect(tips).to_be_visible()
    page.get_by_role("button", name="J'ai compris").click()
    expect(tips).to_be_hidden()
    page.reload()  # the example starts again from its beginning (TR-FUN-990.5)
    tick(page, 6000)
    expect(page.locator("#s-edit")).to_be_visible()
    expect(tips).to_be_hidden()
