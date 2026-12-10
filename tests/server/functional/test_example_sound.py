"""
version: 2
path: tests/server/functional/test_example_sound.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-190
Description: real-model test (on demand: `pytest --models`, models/ filled) — the committed
             sound of the example, decoded as the application decodes a recording, aligned
             again passage by passage (outside the overlap zone) with the alignment model of
             its language: every word starts within 0.2 s of the time the example shows
             (190.3); transcribed by the most accurate recognition model, outside the overlap
             zone, the sound gives its text (190.6).
"""

import json
import re
import wave
from pathlib import Path
from typing import Any

import pytest

from app.server.adapters import media
from app.server.adapters.speech import FasterWhisper, WhisperXAligner
from app.server.config import EXAMPLE_FILE, REPO_ROOT
from app.server.models.speech import AsrSegment, AsrWord, Device
from app.server.services.models import snapshot_dir
from tests.server.fakes import CATALOGUE

pytestmark = [pytest.mark.functional, pytest.mark.models]

MODELS = REPO_ROOT / "models"
MARGIN = 0.3  # sound kept around a passage (s)
TOLERANCE = 0.2
MOST_ACCURATE = "large-v3"  # recognition model of the catalogue: «Le plus précis»
MAX_WER = 0.10


def passages(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Runs of words of one speaker outside the overlap zone."""
    runs: list[list[dict[str, Any]]] = []
    for w in words:
        if w["ov"] is not None:
            continue
        if runs and runs[-1][-1]["spk"] == w["spk"] and runs[-1][-1]["id"] == w["id"] - 1:
            runs[-1].append(w)
        else:
            runs.append([w])
    return runs


def cut(wav: Path, start: float, end: float, target: Path) -> Path:
    with wave.open(str(wav), "rb") as source, wave.open(str(target), "wb") as out:
        out.setparams(source.getparams())
        source.setpos(round(start * media.SAMPLE_RATE))
        out.writeframes(source.readframes(round((end - start) * media.SAMPLE_RATE)))
    return target


@pytest.mark.req("TR-FUN-190.3")
@pytest.mark.parametrize("lang", ["fr", "en"])
def test_every_word_of_the_example_starts_within_a_fifth_of_a_second_of_its_sound(
    tmp_path: Path, lang: str
) -> None:
    entry = CATALOGUE.default("alignment", "en" if lang == "en" else "fr")
    model = snapshot_dir(MODELS, entry)
    if not model.is_dir():
        pytest.skip("models/ is not filled: run `make models`")
    data = json.loads(EXAMPLE_FILE.read_text(encoding="utf-8"))[lang]
    wav = tmp_path / "example.wav"
    length = media.decode(EXAMPLE_FILE.parent / f"{lang}.ogg", wav)
    assert abs(length - data["duration"]) < TOLERANCE
    aligner, late = WhisperXAligner(), []
    for run in passages(data["words"]):
        start, end = max(0.0, run[0]["s"] - MARGIN), min(length, run[-1]["e"] + MARGIN)
        spoken = [w for w in run if any(c.isalnum() for c in w["w"])]
        words = tuple(AsrWord(" " + w["w"], w["s"] - start, w["e"] - start, 1.0) for w in spoken)
        segment = AsrSegment(
            " " + " ".join(w["w"] for w in spoken), 0.0, end - start, 1.0, 0.0, words
        )
        part = cut(wav, start, end, tmp_path / "passage.wav")
        times = aligner(part, [segment], model, lang, Device("cpu", "int8"))
        for w, found in zip(spoken, times, strict=True):
            if found is None or abs(found[0] + start - w["s"]) > TOLERANCE:
                late.append((w["id"], w["w"], w["s"], found and round(found[0] + start, 2)))
    assert late == []


def said(text: str) -> list[str]:
    """Words of a text without punctuation or case."""
    return re.sub(
        r"[^\w' -]", " ", text.lower().replace("\N{RIGHT SINGLE QUOTATION MARK}", "'")
    ).split()


def word_error_rate(expected: list[str], heard: list[str]) -> float:
    row = list(range(len(heard) + 1))
    for i, a in enumerate(expected, 1):
        diagonal, row[0] = row[0], i
        for j, b in enumerate(heard, 1):
            diagonal, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, diagonal + (a != b))
    return row[-1] / len(expected)


@pytest.mark.req("TR-FUN-190.6")
@pytest.mark.parametrize("lang", ["fr", "en"])
def test_the_sound_of_the_example_is_recognised_as_its_text(tmp_path: Path, lang: str) -> None:
    entry = CATALOGUE.get(MOST_ACCURATE)
    assert entry is not None
    model = snapshot_dir(MODELS, entry)
    if not model.is_dir():
        pytest.skip("models/ is not filled: run `make models`")
    data = json.loads(EXAMPLE_FILE.read_text(encoding="utf-8"))[lang]
    zone = [w for w in data["words"] if w["ov"] is not None]
    wav = tmp_path / "example.wav"
    media.decode(EXAMPLE_FILE.parent / f"{lang}.ogg", wav)
    with wave.open(str(wav), "rb") as source:
        params, frames = source.getparams(), bytearray(source.readframes(source.getnframes()))
    begin = round((min(w["s"] for w in zone) - MARGIN) * media.SAMPLE_RATE) * 2
    end = round((max(w["e"] for w in zone) + MARGIN) * media.SAMPLE_RATE) * 2
    frames[begin:end] = bytes(end - begin)  # the overlap zone silenced
    with wave.open(str(wav), "wb") as out:
        out.setparams(params)
        out.writeframes(bytes(frames))
    segments = FasterWhisper()(
        wav, model, lang, Device("cpu", "int8"), lambda _: None, lambda: False
    )
    expected = said(" ".join(w["w"] for w in data["words"] if w["ov"] is None))
    heard = said(" ".join(s.text for s in segments))
    assert word_error_rate(expected, heard) <= MAX_WER, " ".join(heard)
