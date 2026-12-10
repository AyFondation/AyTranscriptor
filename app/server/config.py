"""
version: 9
path: app/server/config.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-300, TR-TEC-310, TR-TEC-320, TR-TEC-330, TR-TEC-370, TR-TEC-410, TR-TEC-420,
  TR-TEC-690, TR-FUN-170, TR-TEC-440, TR-FUN-190
Description: single source of truth for runtime configuration.

Every setting is declared once here (type, default, validation). Values are resolved,
lowest to highest precedence:
    1. defaults below
    2. secret files: `secrets/<NAME>` at the repo root, one file per secret, content = value
       (git-ignored, unreadable by Claude Code; in containers `/srv/secrets`, where the
       Kubernetes Secret is mounted)
    3. the repo-root `.env` file — NON-secret settings only (template: `.env.example`);
       a secret found there is rejected at startup
    4. process environment variables (Docker image, Kubernetes, shell)
Env var / file names are `TRANSCRIPTOR_<FIELD>`, except secrets, which keep the names their
libraries expect (`HF_TOKEN`). Tests build `Settings` through tests/helpers.make_settings()
(no `.env`, empty secrets dir), so a developer's local values never leak into the suite.
`tests/server/unit/test_config.py` checks that `.env.example` lists exactly the
non-secret keys.
"""

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, SecretStr
from pydantic.fields import FieldInfo
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / ".env"
SECRETS_DIR = REPO_ROOT / "secrets"
CATALOGUE_FILE = REPO_ROOT / "models.toml"  # models the application can use (TR-TEC-370)
PYPROJECT_FILE = REPO_ROOT / "pyproject.toml"  # version, licence, dependencies (TR-TEC-690)
ENV_PREFIX = "TRANSCRIPTOR_"
UI_DIR = REPO_ROOT / "app" / "ui"
EXAMPLE_FILE = UI_DIR / "example" / "example.json"  # voices of the example (TR-FUN-190)


class Settings(BaseSettings):
    """Every runtime setting: type, default, validation.

    Requirements: TR-TEC-300, TR-TEC-310, TR-TEC-330, TR-TEC-370, TR-FUN-170
    """

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        env_ignore_empty=True,  # `KEY=` in .env means "use the default"
        # Only when present: pydantic-settings warns about a missing directory.
        secrets_dir=SECRETS_DIR if SECRETS_DIR.is_dir() else None,
        extra="ignore",  # .env may hold variables for other tools
        populate_by_name=True,
    )

    # --- Server ---
    host: str = "127.0.0.1"  # this machine only; the image sets 0.0.0.0 (TR-TEC-440)
    port: int = Field(default=8000, ge=1, le=65535)

    # --- Storage ---
    data_dir: Path = REPO_ROOT / "data"  # jobs: audio, transcripts, exports
    max_upload_bytes: int = Field(default=2 * 1024**3, ge=1)  # 2 GB (TR-FUN-170.1)
    models_dir: Path = REPO_ROOT / "models"  # Hugging Face / Whisper model cache

    # --- Pipeline ---
    language: str = "fr"
    # Key of a speech model of models.toml; unset: the catalogue default (TR-TEC-370.3)
    whisper_model: str | None = None
    device: Literal["auto", "cpu", "cuda"] = "auto"
    low_confidence: float = Field(default=0.6, ge=0.0, le=1.0)
    overlap_separation: bool = False  # N2 (PixIT), untested on French
    offline: bool = False  # True: never download models, use models_dir only

    # --- Secrets (type SecretStr ⇒ file in secrets/, never in .env) ---
    hf_token: SecretStr | None = Field(default=None, validation_alias="HF_TOKEN")

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Precedence (highest first): init, environment, `.env` (secrets refused), secrets/.

        Requirements: TR-TEC-310, TR-TEC-330
        """
        return (
            init_settings,
            env_settings,
            _RejectSecrets(dotenv_settings),
            file_secret_settings,
        )


def _field_env_name(name: str) -> str:
    alias = Settings.model_fields[name].validation_alias
    return alias if isinstance(alias, str) else f"{ENV_PREFIX}{name.upper()}"


def secret_names() -> set[str]:
    """File / env names of the secret settings (stored in secrets/).

    Requirements: TR-TEC-320, TR-TEC-330
    """
    return {
        _field_env_name(name)
        for name, field in Settings.model_fields.items()
        if "SecretStr" in str(field.annotation)
    }


def env_var_names() -> set[str]:
    """Names of the non-secret settings (the keys of .env.example).

    Requirements: TR-TEC-320
    """
    return {_field_env_name(name) for name in Settings.model_fields} - secret_names()


class _RejectSecrets(PydanticBaseSettingsSource):
    """The .env source, refusing secrets: a secret written in .env is a configuration error."""

    def __init__(self, source: PydanticBaseSettingsSource) -> None:
        super().__init__(source.settings_cls)
        self._source = source
        self._forbidden = {n.lower() for n in secret_names()} | {
            name
            for name, field in Settings.model_fields.items()
            if "SecretStr" in str(field.annotation)
        }

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[Any, str, bool]:
        return None, field_name, False  # values come from __call__, as for the wrapped source

    def __call__(self) -> dict[str, Any]:
        values = self._source()
        leaked = sorted(k for k in values if k.lower() in self._forbidden)
        if leaked:
            raise ValueError(
                f"Secret(s) {', '.join(leaked)} found in .env: move each one to "
                f"secrets/<NAME> (one file per secret) and remove it from .env."
            )
        return values


# Switches of the libraries, set before any of them is imported: no telemetry (TR-TEC-420;
# pyannote.audio 4 sends usage traces to otel.pyannote.ai unless told not to) and models from
# models_dir only, never downloaded while the application runs (TR-TEC-410).
LIBRARY_ENVIRONMENT = {
    "PYANNOTE_METRICS_ENABLED": "false",
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "DO_NOT_TRACK": "1",
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
}


def apply_library_environment() -> None:
    """Set the library switches in the process environment (the one place that does).

    Requirements: TR-TEC-410, TR-TEC-420
    """
    os.environ.update(LIBRARY_ENVIRONMENT)


@lru_cache
def get_settings() -> Settings:
    """Process-wide settings, read once.

    Requirements: TR-TEC-300
    """
    return Settings()
