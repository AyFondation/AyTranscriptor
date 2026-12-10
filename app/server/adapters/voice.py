"""
version: 1
path: app/server/adapters/voice.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-190
Description: speech synthesis for the example (`make example-audio`, never run by the server):
             Piper voices fetched from Hugging Face at a pinned revision, one sentence said by
             one speaker of a voice into a WAV file. Piper is a development dependency; it is
             imported only here, when the example is built.
"""

import wave
from importlib import metadata
from pathlib import Path
from typing import Any, Protocol

import numpy as np


class Synthesizer(Protocol):
    """Says `text` with speaker `speaker` of the voice `model` into the WAV file `target`.

    Requirements: TR-FUN-190
    """

    def __call__(self, model: Path, speaker: int, text: str, target: Path) -> None: ...


def fetch_voice(dataset: str, revision: str, model: str, cache_dir: Path) -> Path:
    """The voice model (and its `.json` configuration beside it), downloaded once.

    Requirements: TR-FUN-190
    """
    from huggingface_hub import hf_hub_download

    for name in (model, model + ".json"):
        path = hf_hub_download(
            dataset, name, revision=revision, local_dir=cache_dir / dataset.replace("/", "--")
        )
    return Path(path).with_suffix("")  # the .onnx file


def piper_version() -> str:
    """The version of the synthesis engine, for «À propos».

    Requirements: TR-FUN-190
    """
    return metadata.version("piper-tts")


class PiperSynthesizer:
    """Piper, voices loaded once.

    Requirements: TR-FUN-190
    """

    def __init__(self) -> None:
        self._voices: dict[Path, Any] = {}

    def __call__(self, model: Path, speaker: int, text: str, target: Path) -> None:
        from piper_tts import PiperVoice, SynthesisConfig

        voice = self._voices.get(model)
        if voice is None:
            voice = self._voices[model] = PiperVoice.load(model)
        chunks = list(voice.synthesize(text, SynthesisConfig(speaker_id=speaker)))
        samples = np.concatenate([c.audio_float_array for c in chunks])
        with wave.open(str(target), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(chunks[0].sample_rate)
            out.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
