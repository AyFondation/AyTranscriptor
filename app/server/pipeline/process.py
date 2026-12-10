"""
version: 3
path: app/server/pipeline/process.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-100, TR-TEC-110, TR-TEC-120, TR-TEC-130, TR-TEC-140, TR-TEC-180,
  TR-TEC-560, TR-FUN-210, TR-TEC-390, TR-FUN-960
Description: one recording → one transcript, through decode → language (chosen, or detected
             among French and English) → recognition → alignment (model of the language) →
             diarization → overlap detection → merge. Reports the step (1-5, TR-FUN-210.2) and
             a percentage that never goes back; checks for cancellation between stages (and
             between recognised segments, in the recognizer). The engines are injected: real
             ones in the application, fakes in tests.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.server.adapters.speech import Aligner, Diarizer, LanguageDetector, Recognizer
from app.server.models.job import UiLanguage
from app.server.models.speech import Cancelled, Device
from app.server.models.transcript import Meta, Transcript
from app.server.pipeline.merge import (
    consistent,
    merge,
    overlap_regions,
    recognised_words,
    speaker_count,
)

Report = Callable[[int, int], None]  # step 1-5, overall percentage
Decoder = Callable[[Path, Path], float]
AlignmentModel = Callable[[str], tuple[Path, str]]  # language → snapshot, hf_id@revision
LANGUAGES = ("fr", "en")  # supported (TR-TEC-390)

# Share of the bar of each step (start %, end %); 100 % is reached once the transcript is
# saved, by the job service (TR-FUN-210.3).
SPAN = {1: (0, 5), 2: (5, 60), 3: (60, 90), 4: (90, 93), 5: (93, 99)}
ASR_END = 50  # recognition 5-50 %, alignment 50-60 %


@dataclass(frozen=True)
class Engines:
    """The engines the pipeline drives.

    Requirements: TR-TEC-100
    """

    decode: Decoder
    detect: LanguageDetector
    recognize: Recognizer
    align: Aligner
    diarize: Diarizer


@dataclass(frozen=True)
class Models:
    """Local snapshot directory of each model, and its `hf_id@revision` for the metadata; the
    alignment model is provided once the language is known.

    Requirements: TR-TEC-100, TR-TEC-560, TR-TEC-390
    """

    speech: Path
    alignment: AlignmentModel
    diarization: Path
    names: dict[str, str]


@dataclass(frozen=True)
class Request:
    """What to process and how.

    Requirements: TR-TEC-100, TR-TEC-560
    """

    source: Path
    workdir: Path
    file: str
    hint: str
    language: str  # `auto`, or the language chosen in «Réglages»
    fallback: str  # the `language` setting, when detection finds no speech
    device: Device
    app_version: str
    settings: dict[str, Any]
    ui_language: UiLanguage = "fr"  # language of the voices' default names (TR-TEC-150.4)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def process(
    request: Request,
    engines: Engines,
    models: Models,
    report: Report,
    stop: Callable[[], bool],
) -> Transcript:
    """Run every stage and return the transcript (not yet saved).

    Requirements: TR-TEC-100, TR-TEC-110, TR-TEC-120, TR-TEC-130, TR-TEC-140, TR-TEC-180,
    TR-TEC-560, TR-FUN-210
    """
    started = _now()

    def check() -> None:
        if stop():
            raise Cancelled

    report(1, SPAN[1][0])
    wav = request.workdir / "audio.wav"
    duration = engines.decode(request.source, wav)
    report(1, SPAN[1][1])
    check()

    def asr_progress(fraction: float) -> None:
        start = SPAN[2][0]
        report(2, start + int((ASR_END - start) * max(0.0, min(1.0, fraction))))

    report(2, SPAN[2][0])
    language, source = request.language, "chosen"
    if language not in LANGUAGES:
        found = engines.detect(wav, models.speech, request.device, LANGUAGES)
        language, source = (found, "detected") if found else (request.fallback, "setting")
    check()
    segments = engines.recognize(wav, models.speech, language, request.device, asr_progress, stop)
    report(2, ASR_END)
    check()
    alignment, alignment_name = models.alignment(language)
    aligned = engines.align(wav, segments, alignment, language, request.device)
    words = consistent(recognised_words(segments, aligned), duration)
    report(2, SPAN[2][1])
    check()

    report(3, SPAN[3][0])
    diarization = engines.diarize(
        wav, speaker_count(request.hint), models.diarization, request.device
    )
    report(3, SPAN[3][1])
    check()

    report(4, SPAN[4][0])
    regions = overlap_regions(diarization.turns)
    report(4, SPAN[4][1])
    check()

    report(5, SPAN[5][0])
    speakers, merged = merge(words, diarization.exclusive, regions, request.ui_language)
    transcript = Transcript(
        file=request.file,
        duration=round(duration, 3),
        device=request.device.name,
        revision=0,
        meta=Meta(
            app_version=request.app_version,
            models={**models.names, "alignment": alignment_name},
            language=language,
            language_source=source,
            device=request.device.name,
            compute_type=request.device.compute_type,
            settings=request.settings,
            started=started,
            finished=_now(),
        ),
        speakers=speakers,
        words=merged,
    )
    report(5, SPAN[5][1])
    return transcript
