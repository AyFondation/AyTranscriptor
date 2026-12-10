"""
version: 3
path: app/server/services/exports.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-260, TR-FUN-730, TR-FUN-740, TR-FUN-750, TR-FUN-760, TR-FUN-770,
  TR-FUN-960, TR-FUN-560
Description: every export, built from the saved transcript only — plain text, SRT, WebVTT,
             JSON and a Word document — grouped in bubbles and overlap zones exactly as the
             editor shows them (same rules as `blocks()` of app/ui/js/logic.js), and the
             download file name. Fixed words in the language asked (`lang`); the names and
             the text of the transcript are never translated. The JSON export may carry the
             original transcript of the pipeline next to the edited one.
"""

import io
import re
from dataclasses import dataclass
from typing import Literal

from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from docx.shared import RGBColor

from app.server.models.job import UiLanguage
from app.server.models.transcript import Speaker, Transcript, TranscriptWithOriginal, Word

Format = Literal["docx", "txt", "srt", "vtt", "json"]
FORMATS: dict[str, str] = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain; charset=utf-8",
    "srt": "application/x-subrip; charset=utf-8",
    "vtt": "text/vtt; charset=utf-8",
    "json": "application/json",
}
BUBBLE_GAP = 2.5  # seconds of pause that start a new bubble (as the editor)
_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

# Fixed words of the exports in each language (TR-TEC-260.4), as in the UI's text tables.
WORDS: dict[UiLanguage, dict[str, str]] = {
    "fr": {
        "heading": "Transcription : {file}",
        "overlap": "(en même temps)",
        "says": "{name} : {text}",
    },
    "en": {
        "heading": "Transcript: {file}",
        "overlap": "(at the same time)",
        "says": "{name}: {text}",
    },
}


@dataclass(frozen=True)
class Bubble:
    """Consecutive words of one speaker.

    Requirements: TR-FUN-740
    """

    spk: str
    words: tuple[Word, ...]


@dataclass(frozen=True)
class Block:
    """A bubble, or an overlap zone holding one bubble per speaker.

    Requirements: TR-FUN-740
    """

    overlap: bool
    s: float
    e: float
    bubbles: tuple[Bubble, ...]


def blocks(words: list[Word]) -> list[Block]:
    """Bubbles and overlap zones, in order (same rules as the editor).

    Requirements: TR-FUN-740, TR-FUN-750
    """
    out: list[Block] = []
    i = 0
    while i < len(words):
        first = words[i]
        if first.ov:
            zone: list[Word] = []
            while i < len(words) and words[i].ov == first.ov:
                zone.append(words[i])
                i += 1
            groups: dict[str, list[Word]] = {}
            for word in zone:
                groups.setdefault(word.spk, []).append(word)
            out.append(
                Block(
                    True,
                    min(w.s for w in zone),
                    max(w.e for w in zone),
                    tuple(Bubble(spk, tuple(ws)) for spk, ws in groups.items()),
                )
            )
        else:
            run = [first]
            i += 1
            while (
                i < len(words)
                and not words[i].ov
                and words[i].spk == first.spk
                and words[i].s - words[i - 1].e < BUBBLE_GAP
            ):
                run.append(words[i])
                i += 1
            out.append(Block(False, run[0].s, run[-1].e, (Bubble(first.spk, tuple(run)),)))
    return out


def _speaker(t: Transcript, spk: str) -> Speaker:
    return next((s for s in t.speakers if s.id == spk), Speaker(id=spk, name="?", color="#888888"))


def _text(words: tuple[Word, ...]) -> str:
    return " ".join(w.w for w in words)


def clock(t: float) -> str:
    """`m:ss`.

    Requirements: TR-FUN-740
    """
    t = max(0.0, t)
    return f"{int(t // 60)}:{int(t % 60):02d}"


def cue_time(t: float, separator: str) -> str:
    """`HH:MM:SS,mmm` (SRT) or `HH:MM:SS.mmm` (VTT), whole milliseconds.

    Requirements: TR-FUN-750
    """
    ms = round(t * 1000)
    return (
        f"{ms // 3_600_000:02d}:{ms % 3_600_000 // 60_000:02d}:{ms % 60_000 // 1000:02d}"
        f"{separator}{ms % 1000:03d}"
    )


def _says(t: Transcript, bubble: Bubble, lang: UiLanguage) -> str:
    return WORDS[lang]["says"].format(name=_speaker(t, bubble.spk).name, text=_text(bubble.words))


def text_export(t: Transcript, lang: UiLanguage = "fr") -> str:
    """`[m:ss] Nom : texte`, overlap zones with indented lines, blank line between blocks.

    Requirements: TR-FUN-740, TR-FUN-960
    """
    parts = []
    for b in blocks(t.words):
        if not b.overlap:
            parts.append(f"[{clock(b.s)}] {_says(t, b.bubbles[0], lang)}")
        else:
            lines = [f"[{clock(b.s)}] {WORDS[lang]['overlap']}"] + [
                f"    {_says(t, g, lang)}" for g in b.bubbles
            ]
            parts.append("\n".join(lines))
    return "\n\n".join(parts) + "\n"


def subtitles(t: Transcript, kind: Literal["srt", "vtt"], lang: UiLanguage = "fr") -> str:
    """One cue per block, timed on its words, one line per speaker.

    Requirements: TR-FUN-750, TR-FUN-960
    """
    separator = "," if kind == "srt" else "."
    cues = []
    for number, b in enumerate(blocks(t.words), start=1):
        lines = "\n".join(_says(t, g, lang) for g in b.bubbles)
        timing = f"{cue_time(b.s, separator)} --> {cue_time(b.e, separator)}"
        cues.append(f"{number}\n{timing}\n{lines}" if kind == "srt" else f"{timing}\n{lines}")
    body = "\n\n".join(cues) + "\n"
    return body if kind == "srt" else "WEBVTT\n\n" + body


def word_document(t: Transcript, low_confidence: float, lang: UiLanguage = "fr") -> bytes:
    """Title, one paragraph per bubble (name in its colour, time, overlap mark), uncertain
    uncorrected words highlighted in yellow.

    Requirements: TR-FUN-730, TR-FUN-960
    """
    document = Document()
    document.add_heading(WORDS[lang]["heading"].format(file=t.file), level=1)
    for b in blocks(t.words):
        for g in b.bubbles:
            speaker = _speaker(t, g.spk)
            paragraph = document.add_paragraph()
            name = paragraph.add_run(speaker.name)
            name.bold = True
            name.font.color.rgb = RGBColor.from_string(speaker.color[1:].upper())
            mark = " " + WORDS[lang]["overlap"] if b.overlap else ""
            when = paragraph.add_run(f" [{clock(g.words[0].s)}]{mark}")
            when.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
            paragraph.add_run().add_break()
            for index, word in enumerate(g.words):
                run = paragraph.add_run(("" if index == 0 else " ") + word.w)
                if word.p < low_confidence and not word.fx:
                    run.font.highlight_color = WD_COLOR_INDEX.YELLOW
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def export(
    t: Transcript,
    fmt: Format,
    low_confidence: float,
    lang: UiLanguage = "fr",
    original: Transcript | None = None,
) -> bytes:
    """The export of the transcript in one format, its fixed words in `lang`; in JSON, with
    the `original` transcript when given.

    Requirements: TR-TEC-260, TR-FUN-760, TR-FUN-960, TR-FUN-560
    """
    if fmt == "docx":
        return word_document(t, low_confidence, lang)
    if fmt == "json":
        if original is not None:
            both = TranscriptWithOriginal(transcript=t, original=original)
            return both.model_dump_json(indent=2).encode("utf-8")
        return t.model_dump_json(indent=2).encode("utf-8")
    if fmt == "txt":
        return text_export(t, lang).encode("utf-8")
    return subtitles(t, fmt, lang).encode("utf-8")


def file_name(original: str, fmt: str) -> str:
    """`reunion.m4a` → `reunion-transcription.<fmt>`, forbidden characters replaced by `_`.

    Requirements: TR-FUN-770
    """
    stem = re.sub(r"\.[^.]+$", "", original)
    return _FORBIDDEN.sub("_", stem) + f"-transcription.{fmt}"
