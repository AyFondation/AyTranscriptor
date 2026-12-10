"""
version: 2
path: tests/server/unit/test_example.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-190
Description: the sound of the example — built from a small script with a fake synthesizer
             (a tone per speaker, its length from the text; two voice models) and a fake
             aligner (the times it is given, none for a lone «?»): each part said by its person
             (its model and speaker), the two lines of the
             overlap zone at the same time, word times from the aligner, the example as long as
             its sound, the files written (Opus by ffmpeg); and the committed files: present,
             in step with the script, one voice per person, under 1 MB each.
"""

import json
import math
import re
import wave
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.server.adapters import media
from app.server.config import EXAMPLE_FILE, UI_DIR
from app.server.models.speech import AsrSegment
from app.server.services.example import BETWEEN_LINES, FIRST, RATE, ExampleBuilder, write_example

pytestmark = pytest.mark.unit

TOKEN_SECONDS = 0.2
SCRIPT: dict[str, Any] = {
    "voices": {
        lang: {
            "dataset": "rhasspy/piper-voices",
            "revision": "0" * 40,
            "models": {
                name: {"model": f"{lang}/{name}.onnx", "licence": "CC0-1.0", "attribution": name}
                for name in ("one", "two")
            },
            "people": {"A": ["one", 1], "B": ["two", 2]},
        }
        for lang in ("fr", "en")
    },
    "lines": {
        lang: [
            {"spk": "S0", "parts": [["A", "Bonjour tout le monde ?"]]},
            {
                "overlap": [
                    {"spk": "S1", "parts": [["B", "Deux semaines"]]},
                    {"spk": "S2", "parts": [["A", "Non trois *peut-être"]]},
                ]
            },
            {"spk": "S1", "parts": [["B", "Fin"], ["A", "Merci"]]},
        ]
        for lang in ("fr", "en")
    },
}


class FakeVoice:
    """A tone per speaker (100 Hz + 10 Hz per id), TOKEN_SECONDS per word, at 22.05 kHz."""

    def __init__(self) -> None:
        self.said: list[tuple[str, int, str]] = []

    def __call__(self, model: Path, speaker: int, text: str, target: Path) -> None:
        self.said.append((model.stem, speaker, text))
        rate = 22_050
        frames = round(len(text.split(" ")) * TOKEN_SECONDS * rate)
        pitch = 100 + 10 * speaker
        samples = [round(8000 * math.sin(2 * math.pi * pitch * n / rate)) for n in range(frames)]
        with wave.open(str(target), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(rate)
            out.writeframes(np.array(samples, dtype="<i2").tobytes())


def fake_align(
    wav: Path, segments: Sequence[AsrSegment], language: str
) -> list[tuple[float, float] | None]:
    """The times it is given, a little later; a lone «?» is not aligned."""
    return [
        None if w.w.strip() == "?" else (w.s + 0.01, w.e - 0.01)
        for segment in segments
        for w in segment.words
    ]


def builder(voice: FakeVoice) -> ExampleBuilder:
    models = {
        lang: {name: Path(f"{lang}-{name}.onnx") for name in ("one", "two")}
        for lang in ("fr", "en")
    }
    return ExampleBuilder(voice, fake_align, models)


def words_of(data: dict[str, Any], spk: str) -> list[dict[str, Any]]:
    return [w for w in data["words"] if w["spk"] == spk]


@pytest.mark.req("TR-FUN-190.3")
def test_word_times_come_from_the_aligner_and_the_example_lasts_as_long_as_its_sound(
    tmp_path: Path,
) -> None:
    mix, data = builder(FakeVoice()).build(SCRIPT, "fr", tmp_path)
    assert data["duration"] == round(len(mix) / RATE, 2)
    first = data["words"][:5]
    assert [w["w"] for w in first] == ["Bonjour", "tout", "le", "monde", "?"]
    assert first[0]["s"] == pytest.approx(FIRST + 0.01, abs=0.011)
    assert first[3]["e"] == pytest.approx(FIRST + 4 * TOKEN_SECONDS - 0.01, abs=0.011)
    assert first[3]["e"] <= first[4]["s"] <= first[4]["e"]  # «?» placed after its neighbour
    last = data["words"][-1]
    assert last["w"] == "Merci" and last["e"] <= data["duration"] - BETWEEN_LINES + 0.01
    assert [w["p"] for w in data["words"] if w["w"] == "peut-être"] == [0.42]
    assert {w["p"] for w in data["words"] if w["w"] != "peut-être"} == {0.93}


@pytest.mark.req("TR-FUN-190.2")
def test_each_part_is_said_by_its_person_and_the_overlap_lines_start_together(
    tmp_path: Path,
) -> None:
    voice = FakeVoice()
    mix, data = builder(voice).build(SCRIPT, "fr", tmp_path)
    assert voice.said == [
        ("fr-one", 1, "Bonjour tout le monde ?"),
        ("fr-two", 2, "Deux semaines"),
        ("fr-one", 1, "Non trois peut-être"),
        ("fr-two", 2, "Fin"),
        ("fr-one", 1, "Merci"),
    ]
    two, three = words_of(data, "S1")[0], words_of(data, "S2")[0]
    assert two["ov"] == three["ov"] == 1
    assert two["s"] == three["s"]  # heard at the same time
    start = round(two["s"] * RATE)
    both = mix[start : start + RATE // 4]
    alone = mix[round(FIRST * RATE) : round(FIRST * RATE) + RATE // 4]
    assert float(np.max(np.abs(both))) > 1.5 * float(np.max(np.abs(alone)))  # two voices added
    end = words_of(data, "S1")[-2:]  # the last line: «Fin» by B then «Merci» by A
    assert [w["w"] for w in end] == ["Fin", "Merci"] and end[0]["e"] < end[1]["s"]


@pytest.mark.req("TR-FUN-190.1")
def test_the_sounds_the_data_and_the_ui_module_are_written(tmp_path: Path) -> None:
    script = tmp_path / "app" / "ui" / "example" / "script.json"
    script.parent.mkdir(parents=True)
    script.write_text(json.dumps(SCRIPT), encoding="utf-8")
    module = tmp_path / "app" / "ui" / "js" / "example-data.js"
    module.parent.mkdir()
    example = write_example(script, script.parent, module, builder(FakeVoice()), "9.9")
    for lang in ("fr", "en"):
        assert media.has_audio(script.parent / f"{lang}.ogg")
    written = json.loads((script.parent / "example.json").read_text(encoding="utf-8"))
    assert written == example
    assert written["engine"] == {"name": "Piper", "version": "9.9", "licence": "GPL-3.0-or-later"}
    assert written["voices"]["fr"]["people"] == 2
    text = module.read_text(encoding="utf-8")
    assert "// path: app/ui/js/example-data.js\n" in text and "GENERATED" in text
    exported = json.loads(text.split("export const EXAMPLE = ", 1)[1].removesuffix(";\n"))
    assert exported == {"fr": written["fr"], "en": written["en"]}


def committed() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(EXAMPLE_FILE.read_text(encoding="utf-8"))
    return data


@pytest.mark.static
@pytest.mark.req("TR-FUN-190.1")
def test_the_committed_example_is_in_step_with_its_script() -> None:
    script = json.loads((EXAMPLE_FILE.parent / "script.json").read_text(encoding="utf-8"))
    data = committed()
    module = (UI_DIR / "js" / "example-data.js").read_text(encoding="utf-8")
    exported = json.loads(module.split("export const EXAMPLE = ", 1)[1].removesuffix(";\n"))
    for lang, lines in script["lines"].items():
        assert exported[lang] == data[lang]
        said = [
            token.removeprefix("*")
            for line in lines
            for one in line.get("overlap", [line])
            for _, text in one["parts"]
            for token in text.split(" ")
        ]
        assert [w["w"] for w in data[lang]["words"]] == said
        assert (EXAMPLE_FILE.parent / f"{lang}.ogg").is_file()


@pytest.mark.static
@pytest.mark.req("TR-FUN-190.2")
def test_each_person_of_the_example_has_a_voice_of_its_own() -> None:
    script = json.loads((EXAMPLE_FILE.parent / "script.json").read_text(encoding="utf-8"))
    for lang, voice in script["voices"].items():
        people = voice["people"]
        assert len({tuple(v) for v in people.values()}) == len(people) == 3, lang
        assert {model for model, _ in people.values()} <= set(voice["models"]), lang
        # «Voix 1» and «Voix 4» are one person, the speaker split in two (TR-FUN-160.1)
        speakers = {
            one["spk"]: {person for person, _ in one["parts"]}
            for line in script["lines"][lang]
            for one in line.get("overlap", [line])
            if len(one["parts"]) == 1
        }
        assert speakers["S0"] == speakers["S3"] == {"A"}
        assert len({frozenset(p) for s, p in speakers.items() if s != "S3"}) == 3


@pytest.mark.static
@pytest.mark.req("TR-FUN-190.5")
def test_each_sound_of_the_example_weighs_less_than_one_megabyte() -> None:
    sounds = sorted(EXAMPLE_FILE.parent.glob("*.ogg"))
    assert [s.name for s in sounds] == ["en.ogg", "fr.ogg"]
    for sound in sounds:
        assert sound.stat().st_size < 1_000_000, sound.name
        assert re.fullmatch(r"[a-z]{2}\.ogg", sound.name)
