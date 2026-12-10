"""
version: 1
path: app/server/models/speech.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-120, TR-TEC-130, TR-TEC-140, TR-TEC-170
Description: what the speech engines hand to the pipeline — recognised segments and words,
             word times after alignment, speaker turns (with and without overlap), and the
             compute device — independent of the libraries that produce them.
"""

from dataclasses import dataclass, field


class Cancelled(Exception):
    """The job was cancelled while running (TR-TEC-180.3).

    Requirements: TR-TEC-180
    """


class OutOfMemory(RuntimeError):
    """A model did not fit in memory (TR-FUN-250.3, error `out_of_memory`).

    Requirements: TR-TEC-170
    """


@dataclass(frozen=True)
class AsrWord:
    """A recognised word: text (with its leading space / punctuation), start, end, probability.

    Requirements: TR-TEC-120
    """

    w: str
    s: float
    e: float
    p: float


@dataclass(frozen=True)
class AsrSegment:
    """A recognised segment with the quality figures used against hallucinations.

    Requirements: TR-TEC-120
    """

    text: str
    s: float
    e: float
    compression_ratio: float
    avg_logprob: float
    words: tuple[AsrWord, ...]


@dataclass(frozen=True)
class Turn:
    """A speaker speaking from `s` to `e` (seconds).

    Requirements: TR-TEC-140
    """

    speaker: str
    s: float
    e: float


@dataclass(frozen=True)
class Diarization:
    """Who speaks when: turns that may overlap, and one speaker per instant.

    Requirements: TR-TEC-140
    """

    turns: tuple[Turn, ...]
    exclusive: tuple[Turn, ...]


@dataclass(frozen=True)
class SpeakerCount:
    """The speaker-count hint as the diarization takes it (TR-FUN-140.3).

    Requirements: TR-TEC-140
    """

    exact: int | None = None
    minimum: int | None = None


@dataclass(frozen=True)
class Device:
    """Where the models run and with which precision.

    Requirements: TR-TEC-170
    """

    name: str  # "cpu" or "cuda"
    compute_type: str  # faster-whisper: "int8" or "float16"
    label: str = field(default="")  # shown to the user, e.g. the GPU name
