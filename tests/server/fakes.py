"""
version: 3
path: tests/server/fakes.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-720
Description: deterministic fakes of the speech engines (recognition, alignment, diarization),
             a recording generated with ffmpeg, a document opened by LibreOffice when it is
             installed, the catalogue models made "present" in a
             temporary models_dir, and a runtime for create_app(..., runtime=...). Test code
             only: never imported by the application.
"""

import math
import shutil
import struct
import subprocess
import threading
import time
import wave
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from app.server.adapters import media
from app.server.adapters.speech import Progress, StopCheck
from app.server.config import CATALOGUE_FILE
from app.server.models.catalogue import load_catalogue
from app.server.models.speech import (
    AsrSegment,
    AsrWord,
    Cancelled,
    Device,
    Diarization,
    SpeakerCount,
    Turn,
)
from app.server.pipeline.process import Decoder, Engines
from app.server.services.jobs import Runtime
from app.server.services.models import snapshot_dir

CATALOGUE = load_catalogue(CATALOGUE_FILE)
CPU = Device("cpu", "int8", "processeur")

# Two speakers; "et" "moi" said by both at once (overlap 2.0-2.6 s).
SEGMENTS = (
    AsrSegment(
        " Bonjour à tous.",
        0.0,
        1.2,
        1.5,
        -0.2,
        (
            AsrWord(" Bonjour", 0.0, 0.5, 0.95),
            AsrWord(" à", 0.5, 0.7, 0.9),
            AsrWord(" tous.", 0.7, 1.2, 0.4),
        ),
    ),
    AsrSegment(
        " Salut et moi",
        1.4,
        2.6,
        1.4,
        -0.3,
        (
            AsrWord(" Salut", 1.4, 1.9, 0.8),
            AsrWord(" et", 2.0, 2.3, 0.7),
            AsrWord(" moi", 2.3, 2.6, 0.9),
        ),
    ),
)
DIARIZATION = Diarization(
    turns=(Turn("A", 0.0, 1.3), Turn("B", 1.3, 2.6), Turn("A", 2.0, 2.6)),
    exclusive=(Turn("A", 0.0, 1.3), Turn("B", 1.3, 2.6)),
)


def tone(path: Path, seconds: float = 3.0, rate: int = 44_100) -> Path:
    """A stereo 440 Hz sine WAV written in Python (no repository file, no real voice)."""
    frames = int(seconds * rate)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(rate)
        sample = (int(8000 * math.sin(2 * math.pi * 440 * n / rate)) for n in range(frames))
        out.writeframes(b"".join(struct.pack("<hh", v, v) for v in sample))
    return path


def video(path: Path, seconds: float = 1.0) -> Path:
    """A small video with a picture track then a sound track, made by ffmpeg."""
    program = shutil.which("ffmpeg")
    assert program is not None
    subprocess.run(
        [
            program,
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"testsrc=duration={seconds}:size=64x64:rate=5",
            "-f",
            "lavfi",
            "-i",
            f"sine=duration={seconds}",
            "-c:v",
            "mpeg4",
            "-c:a",
            "aac",
            "-shortest",
            str(path),
        ],
        check=True,
        timeout=60,
    )
    return path


def models_present(models_dir: Path) -> None:
    """Every catalogue model 'present' (empty snapshot directories)."""
    for entry in CATALOGUE.entries:
        snapshot_dir(models_dir, entry).mkdir(parents=True, exist_ok=True)


@dataclass
class FakeEngines:
    """Records what the pipeline asked; can block, fail or be slow on demand."""

    segments: Sequence[AsrSegment] = SEGMENTS
    diarization: Diarization = DIARIZATION
    fail: BaseException | None = None
    hold: threading.Event | None = None  # recognition waits for it (checking `stop`)
    recognized: tuple[Path, str, Device] | None = None
    detected: str | None = "fr"  # what detection finds (None: no speech)
    detections: int = 0
    diarized: tuple[SpeakerCount, Path] | None = None

    def recognize(
        self,
        wav: Path,
        model: Path,
        language: str,
        device: Device,
        progress: Progress,
        stop: StopCheck,
    ) -> list[AsrSegment]:
        self.recognized = (model, language, device)
        if self.fail is not None:
            raise self.fail
        while self.hold is not None and not self.hold.is_set():
            if stop():
                raise Cancelled
            time.sleep(0.01)
        for index in range(len(self.segments)):
            progress((index + 1) / len(self.segments))
        return list(self.segments)

    def detect(
        self, wav: Path, model: Path, device: Device, candidates: Sequence[str]
    ) -> str | None:
        self.detections += 1
        return self.detected

    def align(
        self,
        wav: Path,
        segments: Sequence[AsrSegment],
        model: Path,
        language: str,
        device: Device,
    ) -> list[tuple[float, float] | None]:
        words = [w for s in segments for w in s.words]
        return [None if i == 1 else (w.s + 0.01, w.e) for i, w in enumerate(words)]

    def diarize(self, wav: Path, count: SpeakerCount, model: Path, device: Device) -> Diarization:
        self.diarized = (count, model)
        return self.diarization

    def runtime(self, decode: Decoder = media.decode) -> Runtime:
        return Runtime(
            engines=Engines(
                decode=decode,
                detect=self.detect,
                recognize=self.recognize,
                align=self.align,
                diarize=self.diarize,
            ),
            device=lambda: CPU,
            has_audio=media.has_audio,
        )


def libreoffice_converts(document: Path, target: Path) -> bool | None:
    """Whether LibreOffice opens `document` and converts it to PDF; None if not installed."""
    program = shutil.which("soffice") or shutil.which("libreoffice")
    if program is None:
        return None
    done = subprocess.run(
        [program, "--headless", "--convert-to", "pdf", "--outdir", str(target), str(document)],
        capture_output=True,
        check=False,
        timeout=120,
    )
    pdf = target / (document.stem + ".pdf")
    return done.returncode == 0 and pdf.is_file() and pdf.stat().st_size > 0
