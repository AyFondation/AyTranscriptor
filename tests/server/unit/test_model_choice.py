"""
version: 3
path: tests/server/unit/test_model_choice.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-370, TR-FUN-270
Description: which speech model applies — the `whisper_model` setting checked against the
             catalogue at start-up and replacing its default, the user's choice above both and
             kept across restarts, an unreadable preferences file ignored.
"""

from pathlib import Path

import pytest

from app.server.config import CATALOGUE_FILE
from app.server.main import create_app
from app.server.models.catalogue import load_catalogue
from app.server.services.models import (
    PREFERENCES_FILE,
    ModelService,
    ModelUnavailable,
    snapshot_dir,
)
from tests.helpers import make_settings

pytestmark = pytest.mark.unit

CATALOGUE = load_catalogue(CATALOGUE_FILE)


def _service(tmp_path: Path, **overrides: str) -> ModelService:
    return ModelService(make_settings(tmp_path, **overrides), CATALOGUE)


def _present(tmp_path: Path, *keys: str) -> None:
    for key in keys:
        entry = CATALOGUE.get(key)
        assert entry is not None
        snapshot_dir(tmp_path / "models", entry).mkdir(parents=True)


@pytest.mark.req("TR-TEC-370.3")
@pytest.mark.parametrize("key", ["large-v4", "wav2vec2-fr", "community-1"])
def test_whisper_model_not_a_speech_model_stops_the_start_up(tmp_path: Path, key: str) -> None:
    with pytest.raises(ValueError, match=f"whisper_model='{key}' is not a speech model"):
        create_app(make_settings(tmp_path, whisper_model=key))


@pytest.mark.req("TR-TEC-370.3")
def test_whisper_model_replaces_the_catalogue_default(tmp_path: Path) -> None:
    assert _service(tmp_path).current("speech").key == "large-v3-turbo"
    assert _service(tmp_path, whisper_model="medium").current("speech").key == "medium"


@pytest.mark.req("TR-FUN-270.3")
def test_choice_is_kept_by_a_new_service(tmp_path: Path) -> None:
    _present(tmp_path, "large-v3")
    _service(tmp_path).choose("large-v3")
    assert _service(tmp_path).current("speech").key == "large-v3"


@pytest.mark.req("TR-FUN-270.3", "TR-TEC-370.3")
def test_choice_wins_over_the_setting(tmp_path: Path) -> None:
    _present(tmp_path, "large-v3")
    _service(tmp_path, whisper_model="medium").choose("large-v3")
    assert _service(tmp_path, whisper_model="medium").current("speech").key == "large-v3"


@pytest.mark.req("TR-FUN-270.3")
@pytest.mark.parametrize(
    "content",
    ["not json", '["large-v3-turbo"]', '{"speech": "large-v4"}', '{"speech": "wav2vec2-fr"}'],
)
def test_unusable_preferences_are_ignored(tmp_path: Path, content: str) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / PREFERENCES_FILE).write_text(content, encoding="utf-8")
    service = _service(tmp_path, whisper_model="medium")
    assert service.current("speech").key == "medium"
    assert service.current("alignment").key == "wav2vec2-fr"


@pytest.mark.req("TR-TEC-370.2")
def test_a_model_is_used_only_at_its_pinned_revision(tmp_path: Path) -> None:
    entry = CATALOGUE.get("medium")
    assert entry is not None
    repository = tmp_path / "models" / f"models--{entry.hf_id.replace('/', '--')}"
    other = "0" * 40  # another commit of the same repository, e.g. a newer `main`
    (repository / "snapshots" / other).mkdir(parents=True)
    (repository / "refs").mkdir()
    (repository / "refs" / "main").write_text(other, encoding="utf-8")
    service = _service(tmp_path)
    assert not service.available(entry)
    with pytest.raises(ModelUnavailable):
        service.provide(entry)  # never the moving reference, never another commit
    _present(tmp_path, "medium")
    assert service.provide(entry) == repository / "snapshots" / entry.revision
