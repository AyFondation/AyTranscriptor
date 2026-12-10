"""
version: 5
path: app/server/services/models.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-370, TR-TEC-410, TR-TEC-670, TR-FUN-270, TR-TEC-390, TR-FUN-180,
  TR-FUN-960
Description: which model each role uses and which models are present. A model is available
             when its snapshot at the pinned revision is in `models_dir` (Hugging Face cache
             layout). The speech model is, in order: the user's choice (kept in
             `<data_dir>/preferences.json`), the `whisper_model` setting, the catalogue default.
             The language of the next recordings (`auto`, `fr`, `en`) is kept in the same file;
             alignment uses the model of the job's language.
             Models are provided beforehand — embedded in the image, or `make models` for a
             direct run — and never downloaded while the application runs (owner 2026-12-09).
"""

import json
import os
from pathlib import Path
from typing import get_args

from app.server.adapters.hub import Downloader
from app.server.config import Settings
from app.server.models.catalogue import (
    ROLES,
    Catalogue,
    CatalogueEntry,
    Language,
    LanguageChoice,
    LanguageSetting,
    ModelInfo,
    ModelList,
    Role,
)

PREFERENCES_FILE = "preferences.json"


class UnknownModel(LookupError):
    """No speech model of the catalogue has this key.

    Requirements: TR-FUN-270
    """


class ModelUnavailable(RuntimeError):
    """The model is not present in `models_dir`: choosing it would need the internet.

    Requirements: TR-FUN-270, TR-TEC-410
    """


def snapshot_dir(models_dir: Path, entry: CatalogueEntry) -> Path:
    """Where the Hugging Face cache keeps the entry at its pinned revision.

    Requirements: TR-TEC-370
    """
    return models_dir / f"models--{entry.hf_id.replace('/', '--')}" / "snapshots" / entry.revision


def fetch_all(
    catalogue: Catalogue, models_dir: Path, download: Downloader, token: str | None
) -> list[Path]:
    """Download every catalogue model at its pinned revision into `models_dir`, where
    availability looks for it; raise when a snapshot lands anywhere else.

    Requirements: TR-TEC-670
    """
    snapshots = []
    for entry in catalogue.entries:
        path = download(entry.hf_id, entry.revision, models_dir, token)
        expected = snapshot_dir(models_dir, entry)
        if path.resolve() != expected.resolve() or not expected.is_dir():
            raise RuntimeError(f"{entry.hf_id}@{entry.revision}: snapshot not in {expected}")
        snapshots.append(expected)
    return snapshots


class ModelService:
    """Model availability and choice. Built at start-up: an invalid `whisper_model` setting
    stops the application.

    Requirements: TR-TEC-370, TR-FUN-270
    """

    def __init__(self, settings: Settings, catalogue: Catalogue) -> None:
        self._settings = settings
        self._catalogue = catalogue
        self._configured = catalogue.default("speech")
        if settings.whisper_model is not None:
            entry = catalogue.get(settings.whisper_model)
            if entry is None or entry.role != "speech":
                keys = ", ".join(e.key for e in catalogue.entries if e.role == "speech")
                raise ValueError(
                    f"whisper_model={settings.whisper_model!r} is not a speech model of "
                    f"the catalogue ({keys})"
                )
            self._configured = entry

    @property
    def _preferences_file(self) -> Path:
        return self._settings.data_dir / PREFERENCES_FILE

    def _preferences(self) -> dict[str, str]:
        try:
            data = json.loads(self._preferences_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}  # none yet, or unreadable: the configured models apply
        if not isinstance(data, dict):
            return {}
        return {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, str)}

    def available(self, entry: CatalogueEntry) -> bool:
        """The entry is present in `models_dir` at its pinned revision.

        Requirements: TR-TEC-370, TR-FUN-270
        """
        return snapshot_dir(self._settings.models_dir, entry).is_dir()

    def provide(self, entry: CatalogueEntry) -> Path:
        """The local snapshot of the entry; never downloaded here.

        Requirements: TR-TEC-370, TR-TEC-410
        """
        path = snapshot_dir(self._settings.models_dir, entry)
        if not path.is_dir():
            raise ModelUnavailable(entry.key)
        return path

    def current(self, role: Role) -> CatalogueEntry:
        """The model the next recording uses for this role.

        Requirements: TR-TEC-370, TR-FUN-270
        """
        chosen = self._catalogue.get(self._preferences().get(role, ""))
        if chosen is not None and chosen.role == role:
            return chosen
        return self._configured if role == "speech" else self._catalogue.default(role)

    def listing(self) -> ModelList:
        """Every catalogue entry with its availability and whether it is the current one.

        Requirements: TR-TEC-370, TR-FUN-270
        """
        current = {self.current(role).key for role in ROLES if role != "alignment"}
        current |= {e.key for e in self._catalogue.entries if e.role == "alignment" and e.default}
        return ModelList(
            models=[
                ModelInfo(
                    key=e.key,
                    role=e.role,
                    label=e.label,
                    description=e.description,
                    label_en=e.label_en,
                    description_en=e.description_en,
                    licence=e.licence,
                    available=self.available(e),
                    current=e.key in current,
                )
                for e in self._catalogue.entries
            ]
        )

    def choose(self, key: str) -> ModelList:
        """Make an available speech model the current one, kept across restarts.

        Requirements: TR-FUN-270
        """
        entry = self._catalogue.get(key)
        if entry is None or entry.role != "speech":
            raise UnknownModel(key)
        if not self.available(entry):
            raise ModelUnavailable(key)
        self._save("speech", key)
        return self.listing()

    def _save(self, name: str, value: str) -> None:
        preferences = {**self._preferences(), name: value}
        self._preferences_file.parent.mkdir(parents=True, exist_ok=True)
        partial = self._preferences_file.with_suffix(".json.partial")
        partial.write_text(json.dumps(preferences, indent=2) + "\n", encoding="utf-8")
        os.replace(partial, self._preferences_file)  # never a half-written file

    def alignment(self, language: Language) -> CatalogueEntry:
        """The alignment model of a language.

        Requirements: TR-TEC-390
        """
        return self._catalogue.default("alignment", language)

    def language(self) -> LanguageSetting:
        """The language of the next recordings: `auto` (found by the server) unless forced.

        Requirements: TR-TEC-390, TR-FUN-180
        """
        value = self._preferences().get("language", "auto")
        choices: tuple[LanguageChoice, ...] = get_args(LanguageChoice)
        return LanguageSetting(language=next((c for c in choices if c == value), "auto"))

    def choose_language(self, choice: LanguageSetting) -> LanguageSetting:
        """Force the language of the next recordings, or let the server find it; kept across
        restarts.

        Requirements: TR-TEC-390, TR-FUN-180
        """
        self._save("language", choice.language)
        return self.language()
