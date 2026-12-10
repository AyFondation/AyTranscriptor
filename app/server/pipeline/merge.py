"""
version: 2
path: app/server/pipeline/merge.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-150, TR-TEC-530, TR-TEC-540, TR-TEC-550, TR-FUN-140, TR-FUN-320,
  TR-FUN-960
Description: pure logic of the pipeline — speaker-count hint, alignment applied without losing a
             word, times kept consistent, suspicious segments flagged, overlap regions, each
             word given to one speaker and to its overlap zone, speakers numbered and coloured.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.server.models.job import UiLanguage
from app.server.models.speech import AsrSegment, SpeakerCount, Turn
from app.server.models.transcript import PALETTE, Speaker, Word

# Default name of a speaker in each language of the interface (TR-TEC-150.4).
VOICE: dict[UiLanguage, str] = {"fr": "Voix", "en": "Voice"}

# Whisper's own hallucination thresholds (TR-TEC-530.2)
MAX_COMPRESSION_RATIO = 2.4
MIN_AVG_LOGPROB = -1.0
SUSPECT_PROBABILITY = 0.3


@dataclass(frozen=True)
class Timed:
    """A word on its way through the pipeline.

    Requirements: TR-TEC-150
    """

    w: str
    s: float
    e: float
    p: float


def speaker_count(hint: str) -> SpeakerCount:
    """`?` → no constraint; `2`-`4` → exactly; `5+` → at least 5 (TR-FUN-140.3).

    Requirements: TR-FUN-140, TR-TEC-140
    """
    if hint == "5+":
        return SpeakerCount(minimum=5)
    if hint in {"2", "3", "4"}:
        return SpeakerCount(exact=int(hint))
    return SpeakerCount()


def recognised_words(
    segments: Sequence[AsrSegment], aligned: Sequence[tuple[float, float] | None]
) -> list[Timed]:
    """Every recognised word, aligned times when known (ASR times otherwise), probability
    capped for words of suspicious segments. Never adds, drops or reorders a word.

    Requirements: TR-TEC-530, TR-TEC-540, TR-TEC-130
    """
    words: list[Timed] = []
    for segment in segments:
        suspect = (
            segment.compression_ratio > MAX_COMPRESSION_RATIO
            or segment.avg_logprob < MIN_AVG_LOGPROB
        )
        for word in segment.words:
            times = aligned[len(words)] if len(words) < len(aligned) else None
            s, e = times if times is not None else (word.s, word.e)
            p = min(word.p, SUSPECT_PROBABILITY) if suspect else word.p
            words.append(Timed(word.w.strip(), s, e, max(0.0, min(1.0, p))))
    return words


def consistent(words: Sequence[Timed], duration: float) -> list[Timed]:
    """`0 ≤ s ≤ e ≤ duration`, starts never decreasing; the order is kept.

    Requirements: TR-TEC-550
    """
    out: list[Timed] = []
    previous = 0.0
    for word in words:
        s = min(max(word.s, previous, 0.0), duration)
        e = min(max(word.e, s), duration)
        out.append(Timed(word.w, s, e, word.p))
        previous = s
    return out


def overlap_regions(turns: Sequence[Turn]) -> list[tuple[float, float]]:
    """Time spans where at least two different speakers talk, in order.

    Requirements: TR-TEC-150
    """
    events = sorted(
        [(t.s, 1, t.speaker) for t in turns if t.e > t.s]
        + [(t.e, -1, t.speaker) for t in turns if t.e > t.s]
    )
    active: dict[str, int] = {}
    regions: list[tuple[float, float]] = []
    start: float | None = None
    for time, change, who in events:
        active[who] = active.get(who, 0) + change
        talking = sum(1 for n in active.values() if n > 0)
        if talking >= 2 and start is None:
            start = time
        elif talking < 2 and start is not None:
            if time > start:
                regions.append((start, time))
            start = None
    return regions


def _overlap(s: float, e: float, a: float, b: float) -> float:
    return max(0.0, min(e, b) - max(s, a))


def _speaker_of(word: Timed, exclusive: Sequence[Turn]) -> str | None:
    if not exclusive:
        return None
    best = max(exclusive, key=lambda t: _overlap(word.s, word.e, t.s, t.e))
    if _overlap(word.s, word.e, best.s, best.e) > 0:
        return best.speaker
    middle = (word.s + word.e) / 2
    return min(exclusive, key=lambda t: max(t.s - middle, middle - t.e, 0.0)).speaker


def _region_of(word: Timed, regions: Sequence[tuple[float, float]]) -> int | None:
    length = word.e - word.s
    for index, (a, b) in enumerate(regions):
        inside = _overlap(word.s, word.e, a, b)
        if (length > 0 and inside >= length / 2) or (length == 0 and a <= word.s <= b):
            return index
    return None


def merge(
    words: Sequence[Timed],
    exclusive: Sequence[Turn],
    regions: Sequence[tuple[float, float]],
    ui_language: UiLanguage = "fr",
) -> tuple[list[Speaker], list[Word]]:
    """Each word to the speaker with the largest overlap in the exclusive diarization (the
    nearest turn when none overlaps), overlap zones numbered 1, 2… per contiguous run of words
    in one region, speakers `S0, S1…` by first appearance named `Voix n` (`Voice n` for an
    English interface) with palette colours.

    Requirements: TR-TEC-150, TR-TEC-540, TR-FUN-320, TR-FUN-960
    """
    ids: dict[str, str] = {}
    out: list[Word] = []
    zone = 0
    previous_region: int | None = None
    for index, word in enumerate(words):
        label = _speaker_of(word, exclusive) or "unknown"
        spk = ids.setdefault(label, f"S{len(ids)}")
        region = _region_of(word, regions)
        if region is not None and region != previous_region:
            zone += 1
        previous_region = region
        out.append(
            Word(
                id=index,
                w=word.w,
                s=round(word.s, 3),
                e=round(word.e, 3),
                p=round(word.p, 4),
                spk=spk,
                ov=zone if region is not None else None,
                fx=0,
            )
        )
    speakers = [
        Speaker(id=f"S{n}", name=f"{VOICE[ui_language]} {n + 1}", color=PALETTE[n % len(PALETTE)])
        for n in range(len(ids))
    ]
    return speakers, out
