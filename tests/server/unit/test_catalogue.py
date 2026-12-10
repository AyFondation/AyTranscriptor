"""
version: 4
path: tests/server/unit/test_catalogue.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-370, TR-TEC-390
Description: the model catalogue — the committed models.toml is complete, and a catalogue
             with a missing field, a moving revision or a role without exactly one default
             is refused; every supported language has its alignment model.
"""

import tomllib
from pathlib import Path
from typing import Any

import pytest

from app.server.config import CATALOGUE_FILE
from app.server.models.catalogue import ROLES, CatalogueError, load_catalogue

pytestmark = pytest.mark.unit

FIELDS = (
    "key",
    "role",
    "hf_id",
    "revision",
    "licence",
    "label",
    "description",
    "label_en",
    "description_en",
)


def _toml(value: Any) -> str:
    return str(value).lower() if isinstance(value, bool) else repr(value)


def _write(tmp_path: Path, entries: list[dict[str, Any]]) -> Path:
    lines: list[str] = []
    for entry in entries:
        lines.append("[[model]]")
        lines += [f"{k} = {_toml(v)}" for k, v in entry.items()]
    path = tmp_path / "models.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _committed() -> list[dict[str, Any]]:
    with CATALOGUE_FILE.open("rb") as f:
        entries: list[dict[str, Any]] = tomllib.load(f)["model"]
    return entries


@pytest.mark.req("TR-TEC-370.1")
def test_committed_catalogue_is_complete_with_one_default_per_role() -> None:
    catalogue = load_catalogue(CATALOGUE_FILE)
    assert {e.role for e in catalogue.entries} == set(ROLES)
    assert {role: catalogue.default(role).key for role in ROLES} == {
        "speech": "large-v3-turbo",
        "alignment": "wav2vec2-fr",
        "diarization": "community-1",
    }
    assert [e.key for e in catalogue.entries if e.role == "speech"] == [
        "large-v3",
        "large-v3-turbo",
        "medium",
    ]


@pytest.mark.req("TR-TEC-370.1")
@pytest.mark.parametrize("field", FIELDS)
def test_entry_with_a_missing_field_is_refused(tmp_path: Path, field: str) -> None:
    entries = _committed()
    del entries[0][field]
    with pytest.raises(CatalogueError, match=field):
        load_catalogue(_write(tmp_path, entries))


@pytest.mark.req("TR-TEC-370.1")
@pytest.mark.parametrize("revision", ["main", "v1.0", "edaa852"])
def test_revision_must_be_a_commit_hash(tmp_path: Path, revision: str) -> None:
    entries = _committed()
    entries[0]["revision"] = revision
    with pytest.raises(CatalogueError, match="revision"):
        load_catalogue(_write(tmp_path, entries))


@pytest.mark.req("TR-TEC-370.1")
def test_role_without_default_is_refused(tmp_path: Path) -> None:
    entries = [e for e in _committed() if not (e["role"] == "diarization" and e.get("default"))]
    with pytest.raises(CatalogueError, match="'diarization' needs exactly one default"):
        load_catalogue(_write(tmp_path, entries))


@pytest.mark.req("TR-TEC-370.1")
def test_role_with_two_defaults_is_refused(tmp_path: Path) -> None:
    entries = _committed()
    entries[0]["default"] = True  # large-v3, beside large-v3-turbo
    with pytest.raises(CatalogueError, match="'speech' needs exactly one default"):
        load_catalogue(_write(tmp_path, entries))


@pytest.mark.req("TR-TEC-370.1")
def test_key_used_twice_is_refused(tmp_path: Path) -> None:
    entries = _committed()
    entries[2]["key"] = entries[1]["key"]
    with pytest.raises(CatalogueError, match="keys used twice: large-v3-turbo"):
        load_catalogue(_write(tmp_path, entries))


@pytest.mark.req("TR-TEC-370.1")
def test_missing_catalogue_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(CatalogueError, match=r"models\.toml"):
        load_catalogue(tmp_path / "models.toml")


@pytest.mark.req("TR-TEC-390.3")
def test_each_language_has_its_alignment_model() -> None:
    catalogue = load_catalogue(CATALOGUE_FILE)
    assert {lang: catalogue.default("alignment", lang).key for lang in ("fr", "en")} == {
        "fr": "wav2vec2-fr",
        "en": "wav2vec2-en",
    }
    assert catalogue.default("alignment", "en").licence == "Apache-2.0"


@pytest.mark.req("TR-TEC-390.3")
def test_an_alignment_model_without_language_is_refused(tmp_path: Path) -> None:
    entries = _committed()
    del next(e for e in entries if e["key"] == "wav2vec2-en")["language"]
    with pytest.raises(CatalogueError, match="alignment models need a language: wav2vec2-en"):
        load_catalogue(_write(tmp_path, entries))


@pytest.mark.req("TR-TEC-390.3")
def test_a_language_without_its_alignment_model_is_refused(tmp_path: Path) -> None:
    entries = [e for e in _committed() if e["key"] != "wav2vec2-en"]
    with pytest.raises(CatalogueError, match="'alignment', language 'en' needs exactly one"):
        load_catalogue(_write(tmp_path, entries))
