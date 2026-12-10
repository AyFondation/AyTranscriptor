"""
version: 4
path: tests/ui/test_about.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-950, TR-TEC-800, TR-FUN-190
Description: the «À propos» screen in the browser — reached from «Réglages», the application
             with its licence, models / libraries / technical components with version and
             licence, the engine and voices of the example, the search field, the CycloneDX
             download, no request outside the application, and the message when the server
             does not answer.
"""

import importlib.metadata as md
import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Locator, Page, expect

from app.server.config import CATALOGUE_FILE
from app.server.models.catalogue import load_catalogue

pytestmark = pytest.mark.functional


def open_about(page: Page) -> None:
    page.goto("/")
    page.get_by_role("button", name="Réglages").click()
    page.get_by_role("button", name="À propos").click()
    expect(page.get_by_role("heading", name="À propos")).to_be_visible()


def group(page: Page, title: str) -> Locator:
    return page.locator("#alist section", has=page.get_by_role("heading", name=title))


def row(page: Page, name: str) -> Locator:
    return page.locator("#alist tbody tr", has=page.get_by_role("cell", name=name, exact=True))


@pytest.mark.req("TR-FUN-950.1", "TR-TEC-800.2")
def test_about_lists_the_application_models_libraries_and_components(page: Page) -> None:
    open_about(page)
    expect(page.locator("#appinfo")).to_have_text(
        "aytranscriptor 0.1.0 — logiciel libre, licence GPL-3.0-or-later"
    )
    models = f"Modèles ({len(load_catalogue(CATALOGUE_FILE).entries)})"
    headings = page.locator("#alist h2").all_inner_texts()
    assert headings[0] == models
    assert headings[1].startswith("Bibliothèques (") and headings[1] != "Bibliothèques (0)"
    assert headings[2] == "Composants techniques (1)"
    expect(group(page, models).locator("th")).to_have_text(["Nom", "Révision", "Licence"])
    expect(row(page, "pyannote/speaker-diarization-community-1").locator("td")).to_have_text(
        [
            "pyannote/speaker-diarization-community-1",
            "3533c8cf8e369892e6b79ff1bf80f7b0286a54ee",
            "CC-BY-4.0",
        ]
    )
    expect(row(page, "fastapi").locator("td")).to_have_text(
        ["fastapi", md.version("fastapi"), "MIT"]
    )
    expect(row(page, "ffmpeg").locator("td").first).to_have_text("ffmpeg")
    expect(row(page, "pyannote-core").locator("td").last).to_have_text("non déclarée")


@pytest.mark.req("TR-FUN-190.4")
def test_about_names_the_synthesis_engine_and_the_voices_of_the_example(page: Page) -> None:
    open_about(page)
    voices = group(page, "Voix de l\u2019exemple (synthèse vocale) (4)")
    expect(voices.locator("th")).to_have_text(["Nom", "Version", "Licence"])
    expect(row(page, "Piper").locator("td")).to_have_text(
        ["Piper", md.version("piper-tts"), "GPL-3.0-or-later"]
    )
    revision = "3aa81dc90fa03bbac332095ba85e1f705d495d13"
    for name, licence in (
        ("fr_FR-upmc-medium", "CC-BY-SA-4.0"),
        ("fr_FR-siwis-medium", "CC-BY-4.0"),
        ("en_GB-vctk-medium", "CC-BY-4.0"),
    ):
        expect(row(page, name).locator("td")).to_have_text([name, revision, licence])


@pytest.mark.req("TR-FUN-950.1")
def test_search_keeps_the_matching_rows_only(page: Page) -> None:
    open_about(page)
    search = page.get_by_role("searchbox", name="Chercher un nom ou une licence")
    search.fill("speaker-diarization")
    expect(page.locator("#alist tbody tr:visible")).to_have_count(1)
    expect(group(page, "Composants techniques (1)")).to_be_hidden()
    search.fill("CC-BY")  # by licence
    expect(page.locator("#alist tbody tr:visible td:first-child")).to_have_text(
        [
            "pyannote/speaker-diarization-community-1",
            "fr_FR-upmc-medium",
            "fr_FR-siwis-medium",
            "en_GB-vctk-medium",
        ]
    )
    search.fill("no such thing")
    expect(page.locator("#alist tbody tr:visible")).to_have_count(0)
    expect(page.locator("#anone")).to_have_text("Rien ne correspond à ta recherche.")
    search.fill("")
    expect(page.locator("#anone")).to_be_hidden()
    expect(group(page, "Composants techniques (1)")).to_be_visible()


@pytest.mark.req("TR-FUN-950.2")
def test_the_list_is_downloaded_as_a_cyclonedx_file(page: Page, tmp_path: Path) -> None:
    open_about(page)
    with page.expect_download() as info:
        page.get_by_role("link", name="Télécharger la liste").click()
    download = info.value
    assert download.suggested_filename == "aytranscriptor-sbom.cdx.json"
    target = tmp_path / download.suggested_filename
    download.save_as(target)
    bom = json.loads(target.read_text(encoding="utf-8"))
    assert bom["bomFormat"] == "CycloneDX"
    assert bom["metadata"]["component"]["licenses"] == [{"expression": "GPL-3.0-or-later"}]


@pytest.mark.req("TR-FUN-950.3")
def test_about_needs_no_network(page: Page, requests_made: list[str], base_url: str) -> None:
    open_about(page)
    expect(row(page, "fastapi")).to_be_visible()
    origin = urlsplit(base_url).netloc
    assert "/api/about" in [urlsplit(u).path for u in requests_made]
    assert [u for u in requests_made if urlsplit(u).netloc != origin] == []


@pytest.mark.req("TR-FUN-950.1")
def test_back_returns_to_settings(page: Page) -> None:
    open_about(page)
    page.get_by_role("button", name="Retour").click()
    expect(page.get_by_role("heading", name="Réglages")).to_be_visible()


@pytest.mark.req("TR-FUN-950.1")
def test_a_server_that_does_not_answer_gives_a_message(page: Page) -> None:
    page.route("**/api/about", lambda route: route.abort())  # no answer at all
    open_about(page)
    expect(page.locator("#aerr")).to_have_text(
        "Je n\u2019arrive pas à lire la liste. Réessaie dans un moment."
    )
