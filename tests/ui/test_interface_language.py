"""
version: 2
path: tests/ui/test_interface_language.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-960, TR-FUN-910
Description: the interface in French or in English — chosen from the browser's language on
             first use, switched from the top bar on every screen without losing the work and
             kept after a reload, the two text tables complete and alike, no French left in the
             English interface, and the default speaker names and fixed export words of the
             example in the interface language; labels, messages and exports of the logic
             written the English way; no technical jargon in either language.
"""

import re
from collections.abc import Iterator
from typing import Any

import pytest
from playwright.sync_api import Page, expect

from app.server.config import CATALOGUE_FILE, Settings
from app.server.models.catalogue import load_catalogue
from app.server.services.models import PREFERENCES_FILE, snapshot_dir
from tests.ui.editor import PROCESSING_MS, open_example, open_import, tick

pytestmark = pytest.mark.functional

ENGLISH = pytest.mark.browser_context_args(locale="en-GB")


def tables(page: Page) -> dict[str, dict[str, str]]:
    """The two text tables, read from the modules the page loads."""
    page.goto("/")
    result: dict[str, dict[str, str]] = page.evaluate(
        """async () => ({fr: (await import('/js/texts-fr.js')).FR,
                         en: (await import('/js/texts-en.js')).EN})"""
    )
    return result


def french_left(page: Page) -> list[str]:
    """French texts of the table still in the page (text, attributes, hidden parts included,
    the language switch excepted): every piece of at least 8 characters, between the `{…}`
    marks, of a French text that differs from its English one."""
    found: list[str] = page.evaluate(
        """async () => {
            const {FR} = await import('/js/texts-fr.js');
            const {EN} = await import('/js/texts-en.js');
            const body = document.body.cloneNode(true);
            body.querySelector('#lsw')?.remove();  // each language named in its own language
            const html = body.innerHTML;
            const pieces = Object.entries(FR).filter(([k, v]) => v !== EN[k])
                .flatMap(([, v]) => v.replace(/<[^>]+>/g, '').split(/\\{\\w+\\}/))
                .map(p => p.trim()).filter(p => p.length >= 8);
            return [...new Set(pieces)].filter(p => html.includes(p));
        }"""
    )
    return found


def to_english(page: Page) -> None:
    page.locator("#lsw").get_by_role("button", name="English").click()
    expect(page.locator("html")).to_have_attribute("lang", "en")


@pytest.mark.req("TR-FUN-960.1")
@ENGLISH
def test_an_english_browser_gets_the_english_interface(page: Page) -> None:
    page.goto("/")
    expect(page.get_by_role("heading", name="Drop your recording here")).to_be_visible()
    expect(page.locator("html")).to_have_attribute("lang", "en")
    expect(page.get_by_role("button", name="Let\u2019s go")).to_be_disabled()
    expect(page.locator("#lsw [aria-pressed=true]")).to_have_text("English")


@pytest.mark.req("TR-FUN-960.1")
@pytest.mark.parametrize(
    "locale",
    ["fr-FR", pytest.param("de-DE", marks=pytest.mark.browser_context_args(locale="de-DE"))],
)
def test_any_other_browser_gets_the_french_interface(page: Page, locale: str) -> None:
    page.goto("/")
    assert page.evaluate("navigator.language") == locale
    expect(page.get_by_role("heading", name="Dépose ton enregistrement ici")).to_be_visible()
    expect(page.locator("#lsw [aria-pressed=true]")).to_have_text("Français")


@pytest.mark.req("TR-FUN-960.2")
def test_the_switch_changes_every_text_at_once_and_keeps_the_work(page: Page) -> None:
    open_example(page)
    page.locator(".chip input").first.fill("Léa")
    page.locator(".chip input").first.press("Enter")
    expect(page.locator(".chip input").first).to_have_value("Léa")
    to_english(page)
    expect(page.locator("#s-edit")).to_be_visible()  # no reload, still in the editor
    expect(page.locator(".chip input").first).to_have_value("Léa")
    expect(page.get_by_role("button", name="Download")).to_be_visible()
    expect(page.locator("#tip li").first).to_contain_text("Listen to each voice")
    expect(page.locator("#addp")).to_have_text("+ Add a person")
    expect(page.locator("#demonote")).to_contain_text(
        "“Voix 4” is actually the same person as “Voix 1”"
    )
    expect(page.locator(".duoh span")).to_have_text(
        "Here, several people talk at the same time. Listen to check."
    )
    page.get_by_role("button", name="Undo").click()  # the work in progress is still there
    expect(page.locator(".chip input").first).to_have_value("Voix 1")
    page.reload()
    page.get_by_role("link", name="Home").click()
    expect(page.get_by_role("heading", name="Drop your recording here")).to_be_visible()
    page.locator("#lsw").get_by_role("button", name="Français").click()
    expect(page.get_by_role("heading", name="Dépose ton enregistrement ici")).to_be_visible()


@pytest.mark.req("TR-FUN-960.2")
def test_the_switch_is_on_every_screen(page: Page) -> None:
    open_import(page)
    switch = page.locator("#lsw")
    expect(switch).to_be_visible()
    page.get_by_role("button", name="Réglages").click()
    expect(switch).to_be_visible()
    to_english(page)
    expect(page.get_by_role("heading", name="Settings")).to_be_visible()
    page.get_by_role("button", name="About").click()
    expect(switch).to_be_visible()
    expect(page.get_by_role("heading", name="About")).to_be_visible()
    page.get_by_role("button", name="Back").click()
    page.get_by_role("button", name="Back").click()
    page.get_by_role("button", name="Try with an example").click()
    working = "I\u2019m working on \u201cexample-meeting.m4a\u201d"
    expect(page.locator("#wtitle")).to_have_text(working)
    expect(switch).to_be_visible()
    switch.get_by_role("button", name="Français").click()
    expect(page.locator("#wtitle")).to_have_text("Je travaille sur « example-meeting.m4a »")
    expect(page.locator("#steps li").first).to_have_text("Je prépare le fichier")
    page.clock.run_for(PROCESSING_MS)
    expect(page.locator("#s-edit")).to_be_visible()
    expect(switch).to_be_visible()


@pytest.mark.req("TR-FUN-960.3")
def test_the_two_tables_have_the_same_texts(page: Page) -> None:
    both = tables(page)
    fr, en = both["fr"], both["en"]
    assert fr.keys() == en.keys()
    assert [k for k, v in {**fr, **en}.items() if not v.strip()] == []
    marks = re.compile(r"\{\w+\}|<[a-z]+[ >]")

    def shape(text: str) -> list[str]:
        return sorted(marks.findall(text))

    assert [k for k in fr if shape(fr[k]) != shape(en[k])] == []
    assert [k for k in fr if k.endswith(".one") and k[:-4] + ".other" not in fr] == []


@pytest.mark.req("TR-FUN-960.3")
@ENGLISH
def test_no_french_is_left_in_the_english_interface(page: Page) -> None:
    open_import(page)
    seen: dict[str, Any] = {"import": french_left(page)}
    page.get_by_role("button", name="Settings").click()
    expect(page.locator("#models .model")).to_have_count(3)
    seen["settings"] = french_left(page)
    page.get_by_role("button", name="About").click()
    expect(page.locator("#alist h2").first).to_contain_text("Models")
    seen["about"] = french_left(page)
    page.get_by_role("button", name="Back").click()
    page.get_by_role("button", name="Back").click()
    page.get_by_role("button", name="Try with an example").click()
    tick(page, 900)
    seen["progress"] = french_left(page)
    page.clock.run_for(PROCESSING_MS)
    expect(page.locator("#s-edit")).to_be_visible()
    seen["editor"] = french_left(page)
    page.locator(".b .who").first.click()
    seen["picker"] = french_left(page)
    page.keyboard.press("Escape")
    page.locator(".w").first.dblclick()
    seen["correction"] = french_left(page)
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Download").click()
    page.get_by_role("button", name="Plain text").click()
    seen["export"] = french_left(page)
    assert {k: v for k, v in seen.items() if v} == {}


@pytest.mark.req("TR-FUN-960.4")
@ENGLISH
def test_the_example_speaks_the_interface_language_and_so_do_its_names_and_exports(
    page: Page,
) -> None:
    open_import(page)
    page.get_by_role("button", name="Try with an example").click()
    page.clock.run_for(PROCESSING_MS)
    expect(page.locator("#place")).to_have_text("example-meeting.m4a")
    expect(page.locator(".chip input")).to_have_count(4)
    expect(page.locator(".chip input").first).to_have_value("Voice 1")
    expect(page.locator(".b p").first).to_contain_text("Hello everyone")
    page.get_by_role("button", name="+ Add a person").click()
    expect(page.locator(".chip input").last).to_have_value("Voice 5")
    page.get_by_role("button", name="Download").click()
    expect(page.locator(".warnbox")).to_contain_text("have no name yet.")
    page.get_by_role("button", name="Plain text").click()
    preview = page.locator("#prev")
    expect(preview).to_have_value(re.compile(r"^\[0:00\] Voice 1: Hello everyone"))
    expect(preview).to_have_value(re.compile(r"\(at the same time\)\n    Voice 2: Two weeks"))


@pytest.mark.req("TR-FUN-960.3", "TR-FUN-960.4")
@ENGLISH
def test_labels_messages_and_exports_are_written_the_english_way(page: Page) -> None:
    page.goto("/")
    out: dict[str, str] = page.evaluate(
        """async () => {
            const L = await import('/js/logic.js');
            const i18n = await import('/js/i18n.js');
            const t = {file: 'meeting.m4a', duration: 9, speakers: [
                {id: 'A', name: 'Voice 1', color: '#2563eb'},
                {id: 'B', name: 'Ana', color: '#e8590c'}],
                words: [{id: 0, w: 'Hello', s: 0, e: 1, p: 1, spk: 'A', ov: null},
                        {id: 1, w: 'Hi', s: 1.2, e: 2, p: .2, spk: 'B', ov: 1},
                        {id: 2, w: 'Yes', s: 1.3, e: 2, p: 1, spk: 'A', ov: 1}]};
            return {
                file: L.fileLabel('a.m4a', 13002342), giga: L.sizeLabel(2.5 * 1024 ** 3),
                big: L.tooLarge('a.m4a', 3 * 1024 ** 3, 2 * 1024 ** 3),
                date: L.dateLabel('2026-12-09T13:05:00'), status: L.statusLabel('failed'),
                failure: L.failureMessage(['one', 'two'], 'interrupted', 2),
                upload: L.uploadMessage(0, 'a.m4a', 1, 2), device: L.deviceMessage('cpu'),
                srt: L.exportSrt(t), doc: L.exportDoc(t), passages: L.passageLabel(2),
                avatar: L.initial('Voice 7'), toName: String(L.toName('Voice 7')),
                locale: i18n.locale(), decimal: i18n.decimal(1.25, 2),
            };
        }"""
    )
    assert out["file"] == "a.m4a (12.4 MB)"
    assert out["giga"] == "2.5 GB"
    assert out["big"] == "\u201ca.m4a\u201d is too big (3 GB). The maximum is 2 GB."
    assert out["date"] == "9 Dec 2026 at 13:05"
    assert out["status"] == "Didn\u2019t work"
    assert out["failure"] == (
        "It didn\u2019t work at the step \u201ctwo\u201d. The application was stopped during"
        " the work. Start again with the same file."
    )
    assert out["upload"].startswith("I can\u2019t reach the application.")
    assert out["device"].startswith("No NVIDIA graphics card")
    assert out["srt"].startswith("1\n00:00:00,000 --> 00:00:01,000\nVoice 1: Hello\n")
    assert "Ana: Hi\nVoice 1: Yes" in out["srt"]
    assert "<h1>Transcript: meeting.m4a</h1>" in out["doc"] and "(at the same time)" in out["doc"]
    assert (out["passages"], out["avatar"], out["toName"]) == ("2 passages", "7", "true")
    assert (out["locale"], out["decimal"]) == ("en-GB", "1.25")


@pytest.fixture
def accurate(ui_settings: Settings) -> Iterator[None]:
    """«Très précis» (large-v3) present in the models directory; no choice saved yet."""
    entry = load_catalogue(CATALOGUE_FILE).get("large-v3")
    assert entry is not None
    snapshot = snapshot_dir(ui_settings.models_dir, entry)
    snapshot.mkdir(parents=True)
    yield
    snapshot.rmdir()
    (ui_settings.data_dir / PREFERENCES_FILE).unlink(missing_ok=True)


@pytest.mark.req("TR-FUN-960.3")
@pytest.mark.usefixtures("accurate")
@ENGLISH
def test_the_settings_answer_in_english(page: Page) -> None:
    page.goto("/")
    page.get_by_role("button", name="Settings").click()
    absent = page.locator("#models .model").filter(has_text="Fast")
    expect(absent).to_contain_text("Not available without internet")
    page.locator("#models .model").filter(has_text="Very accurate").click()
    expect(page.locator("#toast")).to_have_text(
        "Got it: \u201cVery accurate\u201d for the next recordings"
    )
    expect(page.locator("#models [aria-pressed=true]")).to_contain_text("Chosen")
    expect(page.locator("#langs .opt")).to_have_text(["Find it for me", "French", "English"])
    page.locator("#langs .opt").filter(has_text="English").click()
    expect(page.locator("#toast")).to_have_text("Got it for the next recordings")
    expect(page.locator("#models .model small").first).to_have_text("The most accurate, but slower")


# Technical words a child does not know (TR-FUN-910.1), in both languages.
JARGON = re.compile(
    r"\b(job|api|diari[sz]ation|upload|token|cuda|gpu|cpu|backend|serveur|server|http|"
    r"thread|endpoint|json|pipeline|whisper|pyannote|wav2vec)\b",
    re.IGNORECASE,
)


@pytest.mark.req("TR-FUN-910.1")
def test_no_technical_word_in_any_text_of_either_language(page: Page) -> None:
    both = tables(page)
    found = {
        (lang, key): JARGON.findall(text)
        for lang, table in both.items()
        for key, text in table.items()
        if JARGON.search(text)
    }
    assert found == {}
