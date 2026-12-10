"""
version: 2
path: app/server/adapters/hub.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-670, TR-TEC-140, TR-TEC-370
Description: download of a model from Hugging Face at a pinned revision into a cache directory
             (Hugging Face cache layout: models--<org>--<name>/snapshots/<revision>). Used at
             image build time and by `make models` for a direct run (`python -m
             app.server.build models`), never while the application runs; a missing or refused
             token is told apart (TR-TEC-140.3).
"""

from pathlib import Path
from typing import Protocol

from huggingface_hub import snapshot_download
from huggingface_hub.errors import GatedRepoError, HfHubHTTPError, RepositoryNotFoundError

# Weights for other frameworks: never loaded (torch and CTranslate2 only), left out of the image.
IGNORED = ["*.h5", "*.msgpack", "*.ot", "tf_model*", "flax_model*", "rust_model*"]


class AccessDenied(RuntimeError):
    """Hugging Face refused the download: token missing, invalid, or conditions not accepted.

    Requirements: TR-TEC-140
    """


class Downloader(Protocol):
    """Downloads one model at one revision into `cache_dir`, returns its snapshot directory.

    Requirements: TR-TEC-670
    """

    def __call__(self, hf_id: str, revision: str, cache_dir: Path, token: str | None) -> Path: ...


def download(hf_id: str, revision: str, cache_dir: Path, token: str | None) -> Path:
    """The model `hf_id` at `revision`, downloaded from Hugging Face into `cache_dir`.

    Requirements: TR-TEC-670, TR-TEC-140
    """
    try:
        return Path(
            snapshot_download(
                repo_id=hf_id,
                revision=revision,
                cache_dir=cache_dir,
                token=token,
                ignore_patterns=IGNORED,
            )
        )
    except (GatedRepoError, RepositoryNotFoundError) as e:
        raise AccessDenied(hf_id) from e
    except HfHubHTTPError as e:
        if e.response is not None and e.response.status_code in {401, 403}:
            raise AccessDenied(hf_id) from e
        raise
