"""
version: 4
path: tests/server/integration/test_models_api.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-370, TR-FUN-270, TR-TEC-390, TR-FUN-180
Description: the model routes in-process — listing with availability and current choice,
             choosing a speech model (success, unknown key, absent model, malformed body),
             the choice kept by a restarted application.
"""

import json
from typing import Any

import httpx
import pytest

from app.server.config import CATALOGUE_FILE, Settings
from app.server.main import create_app
from app.server.models.catalogue import load_catalogue
from app.server.services.models import ModelService, snapshot_dir

pytestmark = pytest.mark.integration

CATALOGUE = load_catalogue(CATALOGUE_FILE)


def _present(settings: Settings, *keys: str) -> None:
    for key in keys:
        entry = CATALOGUE.get(key)
        assert entry is not None
        snapshot_dir(settings.models_dir, entry).mkdir(parents=True)


def _by_key(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {m["key"]: m for m in body["models"]}


@pytest.mark.req("TR-TEC-370.4")
async def test_list_gives_every_model_with_availability_and_current_choice(
    settings: Settings, client: httpx.AsyncClient
) -> None:
    _present(settings, "medium", "wav2vec2-fr")
    r = await client.get("/api/models")
    assert r.status_code == 200
    models = _by_key(r.json())
    assert list(models) == [
        "large-v3",
        "large-v3-turbo",
        "medium",
        "wav2vec2-fr",
        "wav2vec2-en",
        "community-1",
    ]
    assert {k for k, m in models.items() if m["available"]} == {"medium", "wav2vec2-fr"}
    assert {k for k, m in models.items() if m["current"]} == {
        "large-v3-turbo",
        "wav2vec2-fr",
        "wav2vec2-en",  # one alignment model per language, both used
        "community-1",
    }
    assert models["large-v3"] == {
        "key": "large-v3",
        "role": "speech",
        "label": "Très précis",
        "description": "Le plus précis, mais plus lent",
        "label_en": "Very accurate",
        "description_en": "The most accurate, but slower",
        "licence": "MIT",
        "available": False,
        "current": False,
    }


@pytest.mark.req("TR-FUN-270.3")
async def test_choose_makes_the_model_current_and_survives_a_restart(
    settings: Settings, client: httpx.AsyncClient
) -> None:
    _present(settings, "large-v3")
    r = await client.put("/api/models/current", json={"key": "large-v3"})
    assert r.status_code == 200
    assert next(k for k, m in _by_key(r.json()).items() if m["current"]) == "large-v3"

    restarted = create_app(settings)
    transport = httpx.ASGITransport(app=restarted)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as again:
        models = _by_key((await again.get("/api/models")).json())
    assert models["large-v3"]["current"] is True
    assert models["large-v3-turbo"]["current"] is False


@pytest.mark.req("TR-FUN-270.4")
async def test_absent_model_cannot_be_chosen(client: httpx.AsyncClient) -> None:
    r = await client.put("/api/models/current", json={"key": "medium"})
    assert r.status_code == 409
    assert r.json() == {"detail": "model not available offline: medium"}
    models = _by_key((await client.get("/api/models")).json())
    assert models["large-v3-turbo"]["current"] is True


@pytest.mark.req("TR-FUN-270.1")
@pytest.mark.parametrize("key", ["large-v4", "wav2vec2-fr"])
async def test_only_speech_models_of_the_catalogue_can_be_chosen(
    settings: Settings, client: httpx.AsyncClient, key: str
) -> None:
    _present(settings, "wav2vec2-fr")
    r = await client.put("/api/models/current", json={"key": key})
    assert r.status_code == 404
    assert r.json() == {"detail": f"unknown speech model: {key}"}


@pytest.mark.req("TR-FUN-270.1")
async def test_choice_without_key_is_refused(client: httpx.AsyncClient) -> None:
    r = await client.put("/api/models/current", json={})
    assert r.status_code == 422


@pytest.mark.req("TR-TEC-370.4")
async def test_availability_follows_the_hugging_face_cache_layout(
    settings: Settings, client: httpx.AsyncClient
) -> None:
    # Written literally, as huggingface_hub lays out a download at a pinned revision.
    hub = settings.models_dir / "models--dropbox-dash--faster-whisper-large-v3-turbo"
    (hub / "snapshots" / "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf").mkdir(parents=True)
    (hub / "snapshots" / "0000000000000000000000000000000000000000").mkdir()  # other revision
    (settings.models_dir / "models--Systran--faster-whisper-medium" / "snapshots").mkdir(
        parents=True
    )  # repository started, pinned revision absent
    models = _by_key((await client.get("/api/models")).json())
    assert {k for k, m in models.items() if m["available"]} == {"large-v3-turbo"}


@pytest.mark.req("TR-TEC-390.5", "TR-FUN-180.4")
async def test_the_language_of_the_recordings_is_found_automatically_unless_forced(
    settings: Settings, client: httpx.AsyncClient
) -> None:
    assert (await client.get("/api/models/language")).json() == {"language": "auto"}
    r = await client.put("/api/models/language", json={"language": "en"})
    assert (r.status_code, r.json()) == (200, {"language": "en"})
    assert (await client.get("/api/models/language")).json() == {"language": "en"}
    assert (await client.put("/api/models/language", json={"language": "de"})).status_code == 422
    saved = json.loads((settings.data_dir / "preferences.json").read_text("utf-8"))
    assert saved["language"] == "en"
    restarted = ModelService(settings, CATALOGUE)  # kept after a restart
    assert restarted.language().language == "en"
