"""
version: 4
path: tests/ui/test_settings.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-270, TR-FUN-180
Description: the «Réglages» screen in the browser — the speech models with their French
             texts, the current one marked, the absent ones greyed out, a choice that is kept,
             and the messages when the server cannot answer; the language of the recordings,
             found automatically unless forced.
"""

from collections.abc import Iterator

import pytest
from playwright.sync_api import Locator, Page, Route, expect

from app.server.config import CATALOGUE_FILE, Settings
from app.server.models.catalogue import load_catalogue
from app.server.services.models import PREFERENCES_FILE, snapshot_dir

pytestmark = pytest.mark.functional

CATALOGUE = load_catalogue(CATALOGUE_FILE)
ABSENT = "Pas disponible sans internet"


@pytest.fixture
def present(ui_settings: Settings) -> Iterator[None]:
    """Only «Très précis» (large-v3) is in the models directory; no choice saved yet."""
    entry = CATALOGUE.get("large-v3")
    assert entry is not None
    snapshot = snapshot_dir(ui_settings.models_dir, entry)
    snapshot.mkdir(parents=True)
    yield
    snapshot.rmdir()
    (ui_settings.data_dir / PREFERENCES_FILE).unlink(missing_ok=True)


def open_settings(page: Page) -> None:
    page.goto("/")
    page.get_by_role("button", name="Réglages").click()
    expect(page.get_by_role("heading", name="Réglages")).to_be_visible()


def model(page: Page, label: str) -> Locator:
    return page.locator("#models .model", has_text=label)


@pytest.mark.req("TR-FUN-270.1")
@pytest.mark.usefixtures("present")
def test_settings_list_the_speech_models_with_the_current_one_marked(page: Page) -> None:
    open_settings(page)
    expect(page.locator("#models .model b")).to_have_text(["Très précis", "Rapide", "Léger"])
    expect(page.locator("#models .model small")).to_have_text(
        [
            "Le plus précis, mais plus lent",
            "Presque aussi précis, et bien plus rapide",
            "Pour les petits ordinateurs, un peu moins précis",
        ]
    )
    expect(page.locator("#models [aria-pressed=true]")).to_have_count(1)
    expect(model(page, "Rapide")).to_have_attribute("aria-pressed", "true")
    expect(model(page, "Rapide")).to_contain_text("Choisi")
    expect(model(page, "Très précis")).not_to_contain_text("Choisi")


@pytest.mark.req("TR-FUN-270.4")
@pytest.mark.usefixtures("present")
def test_absent_models_are_greyed_out(page: Page) -> None:
    open_settings(page)
    for label in ("Rapide", "Léger"):
        expect(model(page, label)).to_be_disabled()
        expect(model(page, label)).to_contain_text(ABSENT)
    expect(model(page, "Très précis")).to_be_enabled()
    expect(model(page, "Très précis")).not_to_contain_text(ABSENT)


@pytest.mark.req("TR-FUN-270.1", "TR-FUN-270.3")
@pytest.mark.usefixtures("present")
def test_a_choice_is_marked_and_kept_after_reloading(page: Page) -> None:
    open_settings(page)
    model(page, "Très précis").click()
    expect(model(page, "Très précis")).to_have_attribute("aria-pressed", "true")
    expect(model(page, "Rapide")).to_have_attribute("aria-pressed", "false")
    expect(page.locator("#toast")).to_contain_text(
        "C\u2019est noté : « Très précis » pour les prochains enregistrements"
    )
    page.reload()
    open_settings(page)
    expect(model(page, "Très précis")).to_contain_text("Choisi")


@pytest.mark.req("TR-FUN-270.1")
def test_back_leads_from_the_settings_to_the_import_screen(page: Page) -> None:
    open_settings(page)
    expect(page.locator("#s-drop")).to_be_hidden()
    page.get_by_role("button", name="Retour").click()
    expect(page.locator("#s-drop")).to_be_visible()


@pytest.mark.req("TR-FUN-270.1")
def test_a_server_that_does_not_answer_gives_a_message(page: Page) -> None:
    page.route("**/api/models", lambda route: route.abort())  # no answer at all
    open_settings(page)
    expect(page.locator("#merr")).to_have_text(
        "Je n\u2019arrive pas à lire les réglages. Réessaie dans un moment."
    )


@pytest.mark.req("TR-FUN-270.4")
@pytest.mark.usefixtures("present")
def test_a_model_that_disappeared_cannot_be_chosen(page: Page, ui_settings: Settings) -> None:
    open_settings(page)
    entry = CATALOGUE.get("large-v3")
    assert entry is not None
    snapshot_dir(ui_settings.models_dir, entry).rmdir()  # removed while the screen is open
    try:
        model(page, "Très précis").click()
        expect(page.locator("#merr")).to_have_text("Ce modèle n\u2019est plus disponible.")
        expect(model(page, "Très précis")).to_be_disabled()
        expect(model(page, "Rapide")).to_have_attribute("aria-pressed", "true")
    finally:
        snapshot_dir(ui_settings.models_dir, entry).mkdir()  # the fixture removes it


@pytest.mark.req("TR-FUN-270.1")
@pytest.mark.usefixtures("present")
def test_a_failed_choice_gives_a_message(page: Page) -> None:
    open_settings(page)

    def refuse(route: Route) -> None:
        if route.request.method == "PUT":
            route.abort()  # the server stopped answering
        else:
            route.continue_()

    page.route("**/api/models/current", refuse)
    model(page, "Très précis").click()
    expect(page.locator("#merr")).to_have_text(
        "Je n\u2019arrive pas à changer de modèle. Réessaie dans un moment."
    )
    expect(model(page, "Rapide")).to_have_attribute("aria-pressed", "true")


@pytest.mark.req("TR-FUN-180.4")
def test_the_language_of_the_recordings_is_automatic_unless_forced(
    page: Page, ui_settings: Settings
) -> None:
    try:
        open_settings(page)
        choices = page.locator("#langs .opt")
        expect(choices).to_have_text(["Trouver toute seule", "Français", "Anglais"])
        expect(choices.filter(has_text="Trouver toute seule")).to_have_attribute(
            "aria-pressed", "true"
        )
        choices.filter(has_text="Anglais").click()
        expect(choices.filter(has_text="Anglais")).to_have_attribute("aria-pressed", "true")
        page.reload()
        open_settings(page)
        expect(choices.filter(has_text="Anglais")).to_have_attribute("aria-pressed", "true")
        assert choices.filter(has_text="Français").get_attribute("aria-pressed") == "false"
    finally:
        (ui_settings.data_dir / PREFERENCES_FILE).unlink(missing_ok=True)
