"""
version: 4
path: app/server/models/catalogue.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-370, TR-FUN-270, TR-TEC-390, TR-FUN-960
Description: the model catalogue (`models.toml`): its entries, the rules a valid catalogue
             follows (every field, a pinned revision, unique keys, one default per role and
             language, a language for every alignment model) and the API messages that list
             the models, choose the speech model and the language of the recordings.
"""

import tomllib
from pathlib import Path
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

Role = Literal["speech", "alignment", "diarization"]
ROLES: tuple[Role, ...] = get_args(Role)
Language = Literal["fr", "en"]
LANGUAGES: tuple[Language, ...] = get_args(Language)
LanguageChoice = Literal["auto", "fr", "en"]


class CatalogueError(ValueError):
    """The catalogue file is missing or breaks a rule.

    Requirements: TR-TEC-370
    """


class CatalogueEntry(BaseModel):
    """One model: role, Hugging Face repository at a pinned commit, licence, texts in French
    and in English.

    Requirements: TR-TEC-370
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str = Field(min_length=1, pattern=r"^[a-z0-9][a-z0-9.-]*$")
    role: Role
    hf_id: str = Field(pattern=r"^[\w.-]+/[\w.-]+$")
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")  # a commit hash, never a branch or tag
    licence: str = Field(min_length=1)
    label: str = Field(min_length=1)
    description: str = Field(min_length=1)
    label_en: str = Field(min_length=1)
    description_en: str = Field(min_length=1)
    default: bool = False
    language: Language | None = None  # alignment models: the language they align


class Catalogue(BaseModel):
    """Every model the application can use, with exactly one default per role (per role and
    language for alignment, whose entries each have a language).

    Requirements: TR-TEC-370, TR-TEC-390
    """

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    entries: tuple[CatalogueEntry, ...] = Field(alias="model", min_length=1)

    @model_validator(mode="after")
    def _rules(self) -> "Catalogue":
        keys = [e.key for e in self.entries]
        twice = sorted({k for k in keys if keys.count(k) > 1})
        if twice:
            raise ValueError(f"keys used twice: {', '.join(twice)}")
        unlanguaged = [e.key for e in self.entries if e.role == "alignment" and not e.language]
        if unlanguaged:
            raise ValueError(f"alignment models need a language: {', '.join(unlanguaged)}")
        for role in ROLES:
            for language in LANGUAGES if role == "alignment" else (None,):
                defaults = [
                    e.key
                    for e in self.entries
                    if e.role == role and e.default and (language is None or e.language == language)
                ]
                if len(defaults) != 1:
                    found = ", ".join(defaults) or "none"
                    which = f"role {role!r}" + (f", language {language!r}" if language else "")
                    raise ValueError(f"{which} needs exactly one default entry (found: {found})")
        return self

    def get(self, key: str) -> CatalogueEntry | None:
        """The entry with this key, if any.

        Requirements: TR-TEC-370
        """
        return next((e for e in self.entries if e.key == key), None)

    def default(self, role: Role, language: Language = "fr") -> CatalogueEntry:
        """The default entry of a role (of a language, for alignment).

        Requirements: TR-TEC-370, TR-TEC-390
        """
        return next(
            e
            for e in self.entries
            if e.role == role and e.default and (role != "alignment" or e.language == language)
        )


def load_catalogue(path: Path) -> Catalogue:
    """Read and validate the catalogue file; `CatalogueError` names the file and the fault.

    Requirements: TR-TEC-370
    """
    try:
        with path.open("rb") as f:
            data = tomllib.load(f)
        return Catalogue.model_validate(data)
    except (OSError, tomllib.TOMLDecodeError, ValidationError) as e:
        raise CatalogueError(f"model catalogue {path}: {e}") from e


class ModelInfo(BaseModel):
    """A catalogue entry as the UI sees it: texts in French and in English, availability,
    current choice.

    Requirements: TR-TEC-370, TR-FUN-270
    """

    key: str
    role: Role
    label: str
    description: str
    label_en: str
    description_en: str
    licence: str
    available: bool  # present in models_dir at its pinned revision
    current: bool  # the model used by the next recording, for its role


class ModelList(BaseModel):
    """Every catalogue entry, in catalogue order.

    Requirements: TR-TEC-370, TR-FUN-270
    """

    models: list[ModelInfo]


class ModelChoice(BaseModel):
    """The speech model chosen by the user.

    Requirements: TR-FUN-270
    """

    key: str


class LanguageSetting(BaseModel):
    """The language of the next recordings: found automatically, or forced.

    Requirements: TR-TEC-390, TR-FUN-180
    """

    language: LanguageChoice
