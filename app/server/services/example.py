"""
version: 2
path: app/server/services/example.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-190, TR-FUN-160
Description: the sound of the example, built on the developer's machine (`make example-audio`)
             from app/ui/example/script.json — each part of a line said by its person's
             synthetic voice (a speaker of one of the voice models of the language), the two
             lines of the overlap zone at the same time, 0.7 s between lines; every word timed
             on the sound built by the alignment model of the application. Writes the Opus
             files (fr.ogg, en.ogg), example.json (words, times, voice models and their
             licences, for «À propos») and the same data as the ES module
             app/ui/js/example-data.js read by the UI. Never run by the server.
"""

import json
import tempfile
import wave
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from app.server.adapters import media
from app.server.adapters.voice import Synthesizer
from app.server.models.speech import AsrSegment, AsrWord

RATE = media.SAMPLE_RATE
FIRST = 0.6  # silence before the first line (s)
BETWEEN_LINES = 0.7
BETWEEN_PARTS = 0.25
UNCERTAIN, CERTAIN = 0.42, 0.93  # probabilities shown for words marked * and the others

Samples = np.ndarray[Any, np.dtype[np.float32]]
# (wav, segments, language) -> the time of every word, None when the word was not aligned
Align = Callable[[Path, Sequence[AsrSegment], str], list[tuple[float, float] | None]]


@dataclass
class _Word:
    w: str
    s: float
    e: float
    p: float
    spk: str
    ov: int | None


def _write_wav(samples: Samples, target: Path) -> None:
    with wave.open(str(target), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


def _read(wav: Path) -> Samples:
    return np.frombuffer(media.pcm(wav), dtype="<i2").astype(np.float32) / np.float32(32768)


def _timed(
    tokens: list[str], times: list[tuple[float, float] | None], length: float
) -> list[tuple[float, float]]:
    """Every token timed: a token the alignment missed (a lone «?») sits between its
    neighbours."""
    result: list[tuple[float, float]] = []
    for i, found in enumerate(times):
        if found is not None:
            result.append(found)
            continue
        start = result[-1][1] if result else 0.0
        after = next((t[0] for t in times[i + 1 :] if t is not None), length)
        result.append((start, max(start, min(after, start + 0.1))))
    return result


@dataclass
class ExampleBuilder:
    """Builds the example of each language from the script.

    Requirements: TR-FUN-190
    """

    synthesize: Synthesizer
    align: Align
    voices: dict[str, dict[str, Path]]  # language -> name of a voice model -> its file

    def _part(
        self, lang: str, voice: tuple[str, int], text: str, work: Path
    ) -> tuple[Samples, list[str]]:
        tokens = text.split(" ")
        said = " ".join(t.removeprefix("*") for t in tokens)
        raw, decoded = work / "part-raw.wav", work / "part.wav"
        model, speaker = voice
        self.synthesize(self.voices[lang][model], speaker, said, raw)
        media.decode(raw, decoded)
        return _read(decoded), tokens

    def _line(
        self, lang: str, line: dict[str, Any], people: dict[str, tuple[str, int]], work: Path
    ) -> tuple[Samples, list[tuple[str, float, float, bool]]]:
        """The sound of one line and its words (text, start, end, uncertain) from its start."""
        sound: list[Samples] = []
        words: list[tuple[str, float, float, bool]] = []
        at = 0.0
        for index, (person, text) in enumerate(line["parts"]):
            if index:
                sound.append(np.zeros(round(BETWEEN_PARTS * RATE), dtype=np.float32))
                at += BETWEEN_PARTS
            samples, tokens = self._part(lang, people[person], text, work)
            length = len(samples) / RATE
            part_wav = work / "aligned.wav"
            _write_wav(samples, part_wav)
            clean = [t.removeprefix("*") for t in tokens]
            step = length / len(tokens)
            segment = AsrSegment(
                " " + " ".join(clean),
                0.0,
                length,
                1.0,
                0.0,
                tuple(
                    AsrWord(" " + t, i * step, (i + 1) * step, CERTAIN) for i, t in enumerate(clean)
                ),
            )
            times = _timed(tokens, self.align(part_wav, [segment], lang), length)
            for token, (s, e) in zip(tokens, times, strict=True):
                words.append((token.removeprefix("*"), at + s, at + e, token.startswith("*")))
            sound.append(samples)
            at += length
        return np.concatenate(sound), words

    def build(
        self, script: dict[str, Any], lang: str, work: Path
    ) -> tuple[Samples, dict[str, Any]]:
        """The whole example of one language: its sound and its transcript data.

        Requirements: TR-FUN-190
        """
        people = {
            person: (str(model), int(speaker))
            for person, (model, speaker) in script["voices"][lang]["people"].items()
        }
        placed: list[tuple[float, Samples]] = []
        words: list[_Word] = []
        at, zones = FIRST, 0
        for line in script["lines"][lang]:
            group = line.get("overlap", [line])
            zone = None
            if "overlap" in line:
                zones += 1
                zone = zones
            end = at
            for one in group:  # the lines of an overlap zone start together
                sound, said = self._line(lang, one, people, work)
                placed.append((at, sound))
                for w, s, e, low in said:
                    p = UNCERTAIN if low else CERTAIN
                    words.append(_Word(w, at + s, at + e, p, one["spk"], zone))
                end = max(end, at + len(sound) / RATE)
            at = end + BETWEEN_LINES
        mix = np.zeros(round(at * RATE), dtype=np.float32)
        for start, sound in placed:
            begin = round(start * RATE)
            mix[begin : begin + len(sound)] += sound
        peak = float(np.max(np.abs(mix)))
        if peak > 0.99:
            mix *= 0.99 / peak
        data = {
            "duration": round(len(mix) / RATE, 2),
            "words": [
                {
                    "id": i,
                    "w": w.w,
                    "s": round(w.s, 2),
                    "e": round(max(w.e, w.s), 2),
                    "p": w.p,
                    "spk": w.spk,
                    "ov": w.ov,
                }
                for i, w in enumerate(words)
            ],
        }
        return mix, data


def write_example(
    script_file: Path,
    sounds_dir: Path,
    data_js: Path,
    builder: ExampleBuilder,
    piper: str,
) -> dict[str, Any]:
    """Build both languages and write the sounds, example.json and the UI module.

    Requirements: TR-FUN-190
    """
    script = json.loads(script_file.read_text(encoding="utf-8"))
    example: dict[str, Any] = {
        "engine": {"name": "Piper", "version": piper, "licence": "GPL-3.0-or-later"},
        "voices": {
            lang: {k: v for k, v in voice.items() if k != "people"}
            | {"people": len({tuple(v) for v in voice["people"].values()})}
            for lang, voice in script["voices"].items()
        },
    }
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for lang in script["lines"]:
            mix, data = builder.build(script, lang, work)
            _write_wav(mix, work / "example.wav")
            media.encode_voice(work / "example.wav", sounds_dir / f"{lang}.ogg")
            example[lang] = data
    text = json.dumps(example, ensure_ascii=False, indent=1)
    (sounds_dir / "example.json").write_text(text + "\n", encoding="utf-8")
    data_js.write_text(
        "// version: 1\n"
        f"// path: {data_js.relative_to(script_file.parents[3]).as_posix()}\n"
        "// project: AyFondation/AyTranscriptor\n"
        "// requirements: TR-FUN-160, TR-FUN-190\n"
        "// Description: GENERATED by `make example-audio` from app/ui/example/script.json —\n"
        "//   never edit by hand. The words of the example timed on its sound, per language.\n"
        "\n"
        "/** @type {{[lang: string]: {duration: number, words: Array<{id: number, w: string,"
        " s: number, e: number, p: number, spk: string, ov: number|null}>}}} */\n"
        "export const EXAMPLE = "
        + json.dumps({lang: example[lang] for lang in script["lines"]}, ensure_ascii=False)
        + ";\n",
        encoding="utf-8",
    )
    return example
