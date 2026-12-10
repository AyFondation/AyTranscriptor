"""
version: 2
path: tests/ui/test_navigation.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-990, TR-FUN-980, TR-FUN-840, TR-FUN-930, TR-FUN-940
Description: moving between the screens in the browser — the same top bar everywhere, one close
             button at the same place, Escape, the home link, an address per screen (Back, Forward,
             reload), the progress screen left without stopping the work, the focus on the title
             of each new screen, the editor closed or its recording deleted; on every screen,
             each control reached with Tab, named, with a visible focus, and large enough; no
             critical issue for axe-core (tests/ui/vendor, v4.14.1, MPL-2.0, injected in the page).
"""

import threading
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Locator, Page, expect

from tests.server.fakes import FakeEngines, tone
from tests.ui.editor import PROCESSING_MS, open_example, open_import

pytestmark = pytest.mark.functional

LISTEN = "J\u2019écoute et j\u2019écris ce qui est dit"


def close(page: Page) -> Locator:
    return page.locator("header").get_by_role("button", name="Fermer")


def settings(page: Page) -> None:
    page.goto("/")
    page.get_by_role("button", name="Réglages").click()
    expect(page.get_by_role("heading", name="Réglages")).to_be_visible()


def about(page: Page) -> None:
    settings(page)
    page.get_by_role("button", name="À propos").click()
    expect(page.get_by_role("heading", name="À propos")).to_be_visible()


def finished(page: Page, url: str, tmp_path: Path, name: str = "reunion.wav") -> str:
    """A recording sent, processed by the fake engines and open in the editor; its job id."""
    page.goto(url + "/")
    page.set_input_files("#file", str(tone(tmp_path / name)))
    page.get_by_role("button", name="C'est parti").click()
    expect(page.locator("#s-edit")).to_be_visible(timeout=15_000)
    return str(httpx.get(url + "/api/jobs").json()[0]["id"])


def jobs(url: str) -> list[dict[str, object]]:
    return list(httpx.get(url + "/api/jobs").json())


@pytest.mark.req("TR-FUN-980.1", "TR-FUN-990.2")
@pytest.mark.parametrize("screen", ["settings", "about"])
def test_settings_and_about_have_a_close_button_in_the_top_right_corner(
    page: Page, screen: str
) -> None:
    (settings if screen == "settings" else about)(page)
    button = close(page)
    expect(button).to_be_visible()
    expect(button).to_have_attribute("title", "Fermer")
    box, width = button.bounding_box(), page.viewport_size
    assert box is not None and width is not None
    assert box["x"] + box["width"] > width["width"] - 60  # top right corner
    assert box["y"] < 64
    assert box["width"] >= 44 and box["height"] >= 44  # large target
    button.focus()
    page.keyboard.press("Enter")  # usable with the keyboard
    expect(page.locator("#s-drop")).to_be_visible()


@pytest.mark.req("TR-FUN-980.2")
def test_close_leads_home_from_settings_and_from_about(page: Page) -> None:
    settings(page)
    close(page).click()
    expect(page.locator("#s-drop")).to_be_visible()
    about(page)
    close(page).click()
    expect(page.locator("#s-drop")).to_be_visible()
    about(page)
    page.get_by_role("button", name="Retour").click()  # «Retour» keeps its behaviour
    expect(page.get_by_role("heading", name="Réglages")).to_be_visible()


@pytest.mark.req("TR-FUN-980.3", "TR-FUN-990.3")
def test_escape_closes_settings_and_about_but_not_a_field_being_typed_in(page: Page) -> None:
    settings(page)
    page.keyboard.press("Escape")
    expect(page.locator("#s-drop")).to_be_visible()
    about(page)
    page.locator("#asearch").fill("mit")
    page.locator("#asearch").press("Escape")  # acts on the field only
    expect(page.get_by_role("heading", name="À propos")).to_be_visible()
    page.get_by_role("heading", name="À propos").click()
    page.keyboard.press("Escape")
    expect(page.locator("#s-drop")).to_be_visible()


@pytest.mark.req("TR-FUN-990.3")
def test_escape_closes_the_editor_unless_the_picker_or_a_dialog_is_open(page: Page) -> None:
    open_example(page)
    page.locator(".b .who").first.click()
    expect(page.locator("#pick")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator("#pick")).to_be_hidden()
    expect(page.locator("#s-edit")).to_be_visible()
    page.get_by_role("button", name="Télécharger").click()
    expect(page.locator("#modal")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator("#modal")).to_be_hidden()
    expect(page.locator("#s-edit")).to_be_visible()
    field = page.locator(".chip input").first
    field.fill("Léa")
    field.press("Escape")  # the name typed is dropped, the editor stays
    expect(page.locator("#s-edit")).to_be_visible()
    page.locator("#place").focus()
    page.keyboard.press("Escape")
    expect(page.locator("#s-drop")).to_be_visible()


@pytest.mark.req("TR-FUN-990.1", "TR-FUN-990.2")
def test_the_top_bar_is_the_same_on_every_screen(page: Page) -> None:
    open_import(page)
    home = page.get_by_role("link", name="Accueil")
    place, switch = page.locator("#place"), page.locator("#lsw")
    gear = page.get_by_role("button", name="Réglages")

    def bar(name: str, closing: bool) -> None:
        expect(home).to_be_visible()
        expect(home).to_contain_text("Transcripteur")
        expect(place).to_have_text(name)
        expect(switch).to_be_visible()
        expect(gear).to_be_visible()
        expect(close(page)).to_be_visible() if closing else expect(close(page)).to_be_hidden()

    bar("", closing=False)
    gear.click()
    bar("Réglages", closing=True)
    x = close(page).bounding_box()
    page.get_by_role("button", name="À propos").click()
    bar("À propos", closing=True)
    assert close(page).bounding_box() == x  # always at the same place
    home.click()
    bar("", closing=False)
    page.get_by_role("button", name="Essayer avec un exemple").click()
    bar("Je travaille sur « exemple-reunion.m4a »", closing=True)
    page.clock.run_for(PROCESSING_MS)
    expect(page.locator("#s-edit")).to_be_visible()
    bar("exemple-reunion.m4a", closing=True)
    home.click()
    expect(page.locator("#s-drop")).to_be_visible()


@pytest.mark.req("TR-FUN-990.4")
def test_leaving_the_progress_screen_does_not_stop_the_work(
    page: Page, jobs_url: str, engines: FakeEngines, tmp_path: Path
) -> None:
    engines.hold = threading.Event()
    page.goto(jobs_url + "/")
    page.set_input_files("#file", str(tone(tmp_path / "long.wav")))
    page.get_by_role("button", name="C'est parti").click()
    expect(page.locator("#steps li.cur")).to_have_text(LISTEN, timeout=5_000)
    close(page).click()
    expect(page.locator("#s-drop")).to_be_visible()
    expect(page.locator("#jlist .jopen").first).to_contain_text("En cours")
    assert jobs(jobs_url)[0]["status"] == "running"
    page.locator("#jlist .jopen").first.click()
    expect(page.locator("#s-work")).to_be_visible()
    expect(page.locator("#steps li.cur")).to_have_text(LISTEN)
    page.keyboard.press("Escape")
    expect(page.locator("#s-drop")).to_be_visible()
    page.get_by_role("button", name="Reprendre « long.wav »").click()
    engines.hold.set()
    expect(page.locator("#s-edit")).to_be_visible(timeout=15_000)


@pytest.mark.req("TR-FUN-990.5")
def test_back_forward_and_reload_follow_the_screens(page: Page) -> None:
    about(page)
    page.go_back()
    expect(page.get_by_role("heading", name="Réglages")).to_be_visible()
    page.go_back()
    expect(page.locator("#s-drop")).to_be_visible()
    page.go_forward()
    expect(page.get_by_role("heading", name="Réglages")).to_be_visible()
    page.reload()
    expect(page.get_by_role("heading", name="Réglages")).to_be_visible()
    page.goto("/#/about")
    expect(page.get_by_role("heading", name="À propos")).to_be_visible()


@pytest.mark.req("TR-FUN-990.5")
def test_reloading_keeps_the_recording_and_restarts_the_example(
    page: Page, jobs_url: str, tmp_path: Path
) -> None:
    job_id = finished(page, jobs_url, tmp_path)
    assert page.url.endswith(f"#/recording/{job_id}")
    page.reload()
    expect(page.locator("#s-edit")).to_be_visible()
    expect(page.locator("#place")).to_have_text("reunion.wav")
    page.go_back()
    expect(page.locator("#s-drop")).to_be_visible()
    page.goto(jobs_url + "/#/example")
    expect(page.locator("#s-work")).to_be_visible()
    expect(page.locator("#place")).to_have_text("Je travaille sur « exemple-reunion.m4a »")


@pytest.mark.req("TR-FUN-990.5")
def test_an_address_of_a_recording_that_no_longer_exists_leads_home(
    page: Page, jobs_url: str
) -> None:
    page.goto(jobs_url + "/#/recording/0d6f1f8e-0000-4000-8000-000000000000")
    expect(page.locator("#s-drop")).to_be_visible()
    expect(page.locator("#err")).to_have_text("Cet enregistrement n\u2019existe plus.")
    assert page.url.endswith("#/")


@pytest.mark.req("TR-FUN-990.6")
def test_the_import_screen_gathers_every_way_in(page: Page, jobs_url: str, tmp_path: Path) -> None:
    finished(page, jobs_url, tmp_path)
    page.get_by_role("link", name="Accueil").click()
    expect(page.locator("#drop")).to_be_visible()
    expect(page.get_by_role("button", name="Essayer avec un exemple")).to_be_visible()
    expect(page.get_by_role("button", name="Reprendre « reunion.wav »")).to_be_visible()
    item = page.locator("#jlist .job").first
    expect(item).to_contain_text("Prêt")
    expect(item.get_by_role("button", name="Supprimer « reunion.wav »")).to_be_visible()


@pytest.mark.req("TR-FUN-990.7")
def test_the_focus_goes_to_the_title_of_each_new_screen(page: Page) -> None:
    settings(page)
    expect(page.locator("#settings-title")).to_be_focused()
    expect(page.locator("#announce")).to_have_text("Réglages")
    assert page.title() == "Réglages — Transcripteur"
    page.get_by_role("button", name="À propos").click()
    expect(page.locator("#about-title")).to_be_focused()
    close(page).click()
    expect(page.locator("#drop-title")).to_be_focused()
    assert page.title() == "Transcripteur"


@pytest.mark.req("TR-FUN-990.7", "TR-FUN-840.1")
def test_closing_the_editor_keeps_every_edit(page: Page, jobs_url: str, tmp_path: Path) -> None:
    job_id = finished(page, jobs_url, tmp_path)
    expect(page.get_by_role("button", name="Nouveau")).to_have_count(0)
    expect(page.locator("#place")).to_be_focused()
    page.locator(".chip input").first.fill("Léa")
    page.locator(".chip input").first.press("Enter")
    close(page).click()
    expect(page.locator("#s-drop")).to_be_visible()
    expect(page.locator("#picked")).to_be_hidden()
    expect(page.get_by_role("button", name="C'est parti")).to_be_disabled()
    expect(page.get_by_role("button", name="Reprendre « reunion.wav »")).to_be_visible()
    saved = httpx.get(f"{jobs_url}/api/jobs/{job_id}/transcript").json()
    assert saved["speakers"][0]["name"] == "Léa"
    page.get_by_role("button", name="Reprendre « reunion.wav »").click()
    expect(page.locator(".chip input").first).to_have_value("Léa")


@pytest.mark.req("TR-FUN-840.2")
def test_the_open_recording_is_deleted_from_the_editor_after_a_confirmation(
    page: Page, jobs_url: str, tmp_path: Path
) -> None:
    finished(page, jobs_url, tmp_path, "secret.wav")
    bin_ = page.locator("header").get_by_role("button", name="Supprimer « secret.wav »")
    bin_.click()
    expect(page.locator("#mt")).to_have_text("Supprimer « secret.wav » ?")
    page.locator("#modal").get_by_role("button", name="Garder").click()
    expect(page.locator("#s-edit")).to_be_visible()
    assert len(jobs(jobs_url)) == 1
    bin_.click()
    page.locator("#modal").get_by_role("button", name="Supprimer").click()
    expect(page.locator("#s-drop")).to_be_visible()
    expect(page.locator("#resume")).to_be_hidden()
    expect(page.locator("#jobs")).to_be_hidden()
    assert jobs(jobs_url) == []


@pytest.mark.req("TR-FUN-840.2")
def test_the_example_has_nothing_to_delete(page: Page) -> None:
    open_example(page)
    expect(page.locator("#del")).to_be_hidden()


CONTROLS = """() => {
    const shown = e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden'
        && !e.closest('[hidden], [inert]');
    return [...document.querySelectorAll(
        'a[href], button, input, select, textarea, [tabindex="0"]'
    )].filter(e => shown(e) && !e.disabled);
}"""

NAME = """e => (e.getAttribute('aria-label')
    || (e.getAttribute('aria-labelledby') || '').split(' ')
        .map(i => document.getElementById(i)?.textContent || '').join('')
    || [...(e.labels || [])].map(l => l.textContent).join('')
    || e.getAttribute('title') || e.textContent || e.value || '').trim()"""


def _screens(page: Page) -> Iterator[str]:
    """Each screen in turn, with no dialog open: import, progress, editor, settings, about."""
    open_import(page)
    yield "import"
    page.get_by_role("button", name="Essayer avec un exemple").click()
    page.clock.run_for(1000)
    yield "progress"
    page.clock.run_for(PROCESSING_MS)
    page.get_by_role("button", name="J'ai compris").click()
    yield "editor"
    page.get_by_role("button", name="Réglages").click()
    yield "settings"
    page.get_by_role("button", name="À propos").click()
    yield "about"


@pytest.mark.req("TR-FUN-930.1")
def test_every_control_is_reached_with_tab_named_and_shows_its_focus(page: Page) -> None:
    for screen in _screens(page):
        controls = page.evaluate_handle(CONTROLS)
        count = page.evaluate("c => c.length", controls)
        unnamed = page.evaluate(f"c => c.filter(e => !({NAME})(e)).map(e => e.outerHTML)", controls)
        assert unnamed == [], screen
        page.evaluate("c => c.forEach((e, i) => e.dataset.probe = i)", controls)
        page.locator("body").focus()
        reached: set[str] = set()
        invisible: list[str] = []
        for _ in range(count * 2 + 4):
            page.keyboard.press("Tab")
            probe = page.evaluate(
                """() => {
                    const e = document.activeElement, s = getComputedStyle(e);
                    if (!e.dataset.probe) return null;
                    const seen = e.matches(':focus-visible')
                        && (s.outlineStyle !== 'none' || s.boxShadow !== 'none');
                    return [e.dataset.probe, seen, e.outerHTML.slice(0, 80)];
                }"""
            )
            if probe:
                reached.add(probe[0])
                if not probe[1]:
                    invisible.append(probe[2])
        missing = page.evaluate(
            """([c, reached]) => c.filter(e => !reached.includes(e.dataset.probe))
                .map(e => e.outerHTML.slice(0, 80))""",
            [controls, sorted(reached)],
        )
        assert missing == [], screen
        assert invisible == [], screen


@pytest.mark.req("TR-FUN-940.1")
def test_buttons_and_chips_are_at_least_44_pixels(page: Page) -> None:
    for screen in _screens(page):
        small = page.evaluate(
            """() => [...document.querySelectorAll('button, .chip, [role="button"]')]
                .filter(e => e.getClientRects().length && !e.closest('[hidden]'))
                .map(e => [e.outerHTML.slice(0, 80), e.getBoundingClientRect()])
                .filter(([, r]) => r.width < 44 || r.height < 44)
                .map(([h, r]) => `${Math.round(r.width)}x${Math.round(r.height)} ${h}`)"""
        )
        assert small == [], screen


AXE = Path(__file__).parent / "vendor" / "axe.min.js"


@pytest.mark.req("TR-FUN-930.3")
def test_no_critical_accessibility_issue_on_any_screen(page: Page) -> None:
    for screen in _screens(page):
        page.add_script_tag(path=AXE)  # inline: no request leaves the page
        page.evaluate(
            """() => { window.critical = null;
                axe.run(document, {resultTypes: ['violations']}).then(r => {
                    window.critical = r.violations.filter(v => v.impact === 'critical')
                        .map(v => `${v.id}: ${v.nodes.map(n => n.target.join(' ')).join(', ')}`);
                }); }"""
        )
        for _ in range(100):  # axe waits on timers: the fake clock moves until it is done
            page.clock.run_for(10)
            critical = page.evaluate("window.critical")
            if critical is not None:
                break
        assert critical == [], screen
