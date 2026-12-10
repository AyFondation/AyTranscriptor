"""
version: 1
path: tests/recordings.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-570
Description: the reference recordings of the real-model tests (`recordings.toml`) — each source
             file downloaded from Hugging Face at its pinned revision and checked against its
             SHA-256 (an altered file is removed), then the excerpt built: every voice of the
             meeting mixed between `start` and `end`, mono 16 kHz WAV, and its human reference
             (`<id>.ref.json`: speaker turns clipped to the excerpt, segments and words whose
             middle falls inside it, times from the start of the excerpt). Run with
             `make test-recordings` (`python -m tests.recordings`); files go to test-recordings/,
             ignored by git and outside the image.
"""

import hashlib
import json
import sys
import tempfile
import tomllib
import wave
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq

from app.server.adapters import media
from app.server.config import REPO_ROOT

LIST = REPO_ROOT / "recordings.toml"
DIRECTORY = REPO_ROOT / "test-recordings"
RATE = media.SAMPLE_RATE


@dataclass(frozen=True)
class Source:
    """One pinned file of a Hugging Face dataset.

    Requirements: TR-TEC-570
    """

    role: str
    dataset: str
    revision: str
    file: str
    sha256: str


@dataclass(frozen=True)
class Recording:
    """One excerpt of `recordings.toml`.

    Requirements: TR-TEC-570
    """

    id: str
    corpus: str
    language: str
    meeting: str
    start: float
    end: float
    licence: str
    attribution: str
    sources: tuple[Source, ...]

    def source(self, role: str) -> Source:
        """The source file playing this role.

        Requirements: TR-TEC-570
        """
        return next(s for s in self.sources if s.role == role)

    def wav(self, directory: Path = DIRECTORY) -> Path:
        """The excerpt, mono 16 kHz WAV.

        Requirements: TR-TEC-570
        """
        return directory / f"{self.id}.wav"

    def reference(self, directory: Path = DIRECTORY) -> Path:
        """The human reference of the excerpt (JSON).

        Requirements: TR-TEC-570
        """
        return directory / f"{self.id}.ref.json"


def load(path: Path = LIST) -> list[Recording]:
    """Every excerpt of the list.

    Requirements: TR-TEC-570
    """
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return [
        Recording(
            **{k: v for k, v in entry.items() if k != "source"},
            sources=tuple(Source(**s) for s in entry["source"]),
        )
        for entry in data["recording"]
    ]


class Altered(Exception):
    """A downloaded file whose SHA-256 is not the pinned one.

    Requirements: TR-TEC-570
    """


Fetch = Callable[[Source, Path], Path]


def hub_fetch(source: Source, directory: Path) -> Path:
    """The source file, downloaded at its pinned revision (public datasets: no token).

    Requirements: TR-TEC-570
    """
    from huggingface_hub import hf_hub_download

    target = directory / ".sources" / source.dataset
    return Path(
        hf_hub_download(
            source.dataset,
            source.file,
            repo_type="dataset",
            revision=source.revision,
            local_dir=target,
        )
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def checked(source: Source, directory: Path, fetch: Fetch) -> Path:
    """The fetched file if its SHA-256 is the pinned one; otherwise removed and refused.

    Requirements: TR-TEC-570
    """
    path = fetch(source, directory)
    found = _sha256(path)
    if found != source.sha256:
        path.unlink()
        raise Altered(f"{source.dataset}/{source.file}: SHA-256 {found}, expected {source.sha256}")
    return path


def _samples(audio: bytes, work: Path) -> np.ndarray[Any, np.dtype[np.float32]]:
    """Any audio file content as mono 16 kHz samples in [-1, 1]."""
    source, decoded = work / "track", work / "track.wav"
    source.write_bytes(audio)
    media.decode(source, decoded)
    raw = np.frombuffer(media.pcm(decoded), dtype="<i2")
    return raw.astype(np.float32) / np.float32(32768)


def _cut(samples: np.ndarray[Any, np.dtype[np.float32]], r: Recording) -> np.ndarray[Any, Any]:
    window = np.zeros(round((r.end - r.start) * RATE), dtype=np.float32)
    part = samples[round(r.start * RATE) : round(r.end * RATE)]
    window[: len(part)] = part
    return window


def _inside(r: Recording, s: float, e: float) -> bool:
    return r.start <= (s + e) / 2 < r.end


def _turn(r: Recording, spk: str, s: float, e: float) -> dict[str, Any] | None:
    s, e = max(s, r.start), min(e, r.end)
    if s >= e:
        return None
    return {"spk": spk, "s": round(s - r.start, 3), "e": round(e - r.start, 3)}


def _summre(r: Recording, tracks: Path, work: Path) -> tuple[np.ndarray[Any, Any], dict[str, Any]]:
    table = pq.read_table(
        tracks,
        columns=["meeting_id", "speaker_id", "audio", "segments"],
        filters=[("meeting_id", "=", r.meeting)],
    )
    mix = np.zeros(round((r.end - r.start) * RATE), dtype=np.float32)
    turns: list[dict[str, Any]] = []
    segments: list[dict[str, Any]] = []
    words: list[dict[str, Any]] = []
    for spk, audio, said in zip(
        table["speaker_id"].to_pylist(),
        table["audio"].to_pylist(),
        table["segments"].to_pylist(),
        strict=True,
    ):
        mix += _cut(_samples(audio["bytes"], work), r)
        for g in said:
            if (turn := _turn(r, spk, g["start"], g["end"])) is not None:
                turns.append(turn)
            if _inside(r, g["start"], g["end"]):
                segments.append({**_shift(r, spk, g["start"], g["end"]), "text": g["transcript"]})
            for w in g["words"]:
                if _inside(r, w["start"], w["end"]):
                    words.append({**_shift(r, spk, w["start"], w["end"]), "w": w["word"]})
    return mix, {"turns": turns, "segments": segments, "words": words}


def _shift(r: Recording, spk: str, s: float, e: float) -> dict[str, Any]:
    return {"spk": spk, "s": round(s - r.start, 3), "e": round(e - r.start, 3)}


def _ami(
    r: Recording, mix_file: Path, text_file: Path, work: Path
) -> tuple[np.ndarray[Any, Any], dict[str, Any]]:
    meetings = pq.ParquetFile(mix_file)
    for batch in meetings.iter_batches(batch_size=1):
        row = batch.to_pylist()[0]
        if row["audio"]["path"].split(".")[0] == r.meeting:
            break
    else:
        raise KeyError(f"meeting {r.meeting} not in {mix_file.name}")
    mix = _cut(_samples(row["audio"]["bytes"], work), r)
    turns = [
        turn
        for spk, s, e in zip(
            row["speakers"], row["timestamps_start"], row["timestamps_end"], strict=True
        )
        if (turn := _turn(r, spk, s, e)) is not None
    ]
    said = pq.read_table(
        text_file,
        columns=["meeting_id", "speaker_id", "begin_time", "end_time", "text"],
        filters=[("meeting_id", "=", r.meeting)],
    ).to_pylist()
    segments = [
        {**_shift(r, g["speaker_id"], g["begin_time"], g["end_time"]), "text": g["text"]}
        for g in said
        if _inside(r, g["begin_time"], g["end_time"])
    ]
    return mix, {"turns": turns, "segments": segments, "words": []}


def build(r: Recording, directory: Path = DIRECTORY, fetch: Fetch = hub_fetch) -> None:
    """Fetch and check the sources, then write the excerpt and its human reference.

    Requirements: TR-TEC-570
    """
    directory.mkdir(parents=True, exist_ok=True)
    files = {s.role: checked(s, directory, fetch) for s in r.sources}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if r.corpus == "SUMM-RE":
            mix, reference = _summre(r, files["tracks"], work)
        elif r.corpus == "AMI":
            mix, reference = _ami(r, files["mix"], files["text"], work)
        else:
            raise ValueError(f"unknown corpus {r.corpus}")
    peak = float(np.max(np.abs(mix))) if len(mix) else 0.0
    if peak > 0.99:  # voices added together: scaled down, never clipped
        mix = mix * (0.99 / peak)
    with wave.open(str(r.wav(directory)), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((mix * 32767).astype("<i2").tobytes())
    for key in ("turns", "segments", "words"):
        reference[key].sort(key=lambda item: (item["s"], item["spk"]))
    header = {"id": r.id, "language": r.language, "duration": r.end - r.start}
    r.reference(directory).write_text(
        json.dumps({**header, "attribution": r.attribution, **reference}, ensure_ascii=False),
        encoding="utf-8",
    )


def main(argv: Sequence[str] = (), directory: Path = DIRECTORY, fetch: Fetch = hub_fetch) -> int:
    """Build every excerpt not built yet (`--again`: all of them).

    Requirements: TR-TEC-570
    """
    again = "--again" in argv
    for r in load():
        if not again and r.wav(directory).is_file() and r.reference(directory).is_file():
            print(f"{r.id}: already there")
            continue
        print(f"{r.id}: {r.corpus} {r.meeting} {r.start:.0f}-{r.end:.0f} s")
        try:
            build(r, directory, fetch)
        except Altered as e:
            print(f"refused: {e}", file=sys.stderr)
            return 1
        print(f"  {r.wav(directory).name} — {r.licence}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
