"""
version: 3
path: tests/server/unit/test_exports.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-730, TR-FUN-740, TR-FUN-750, TR-FUN-760, TR-FUN-770, TR-TEC-260,
  TR-FUN-960
Description: the exports built from a transcript — plain text, SRT, WebVTT, Word document, JSON
             round trip — and the download file names; fixed words in English on demand; the
             Word document opened by LibreOffice (skipped when it is not installed).
"""

import io
from pathlib import Path

import pytest
from docx import Document
from docx.enum.text import WD_COLOR_INDEX

from app.server.models.transcript import PALETTE, Speaker, Transcript, Word
from app.server.services.exports import export, file_name
from tests.server.fakes import libreoffice_converts

pytestmark = pytest.mark.unit

T = Transcript(
    file="réunion.m4a",
    duration=80,
    speakers=[
        Speaker(id="S0", name="Léa", color=PALETTE[0]),
        Speaker(id="S1", name="Voix 2", color=PALETTE[1]),
    ],
    words=[
        Word(id=0, w="Bonjour", s=0.0, e=0.5, p=0.9, spk="S0"),
        Word(id=1, w="tout", s=0.6, e=0.9, p=0.3, spk="S0"),
        Word(id=2, w="le", s=1.0, e=1.2, p=0.3, spk="S0", fx=1),
        Word(id=3, w="monde", s=4.0, e=4.5, p=0.9, spk="S0"),  # pause ≥ 2.5 s: new bubble
        Word(id=4, w="oui", s=65.0, e=65.4, p=0.9, spk="S1", ov=1),
        Word(id=5, w="non", s=65.1, e=65.6, p=0.9, spk="S0", ov=1),
    ],
)


@pytest.mark.req("TR-FUN-740.1", "TR-FUN-740.2", "TR-FUN-740.3")
def test_plain_text() -> None:
    assert export(T, "txt", 0.6).decode("utf-8") == (
        "[0:00] Léa : Bonjour tout le\n\n"
        "[0:04] Léa : monde\n\n"
        "[1:05] (en même temps)\n    Voix 2 : oui\n    Léa : non\n"
    )


@pytest.mark.req("TR-FUN-750.1", "TR-FUN-750.2", "TR-FUN-750.3")
def test_srt_and_vtt() -> None:
    srt = export(T, "srt", 0.6).decode("utf-8")
    assert srt.startswith("1\n00:00:00,000 --> 00:00:01,200\nLéa : Bonjour tout le\n\n2\n")
    assert "3\n00:01:05,000 --> 00:01:05,600\nVoix 2 : oui\nLéa : non\n" in srt
    vtt = export(T, "vtt", 0.6).decode("utf-8")
    assert vtt.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:01.200\nLéa : Bonjour tout le\n")


@pytest.mark.req("TR-FUN-730.1", "TR-FUN-730.2", "TR-FUN-730.3")
def test_word_document() -> None:
    document = Document(io.BytesIO(export(T, "docx", 0.6)))
    paragraphs = [p for p in document.paragraphs if p.text]
    assert paragraphs[0].text == "Transcription : réunion.m4a"
    first = paragraphs[1]
    assert first.runs[0].text == "Léa" and first.runs[0].bold
    assert str(first.runs[0].font.color.rgb) == PALETTE[0][1:].upper()
    highlighted = [r.text.strip() for r in first.runs if r.font.highlight_color]
    assert highlighted == ["tout"]  # "le" is uncertain but corrected
    assert first.runs[-2].font.highlight_color in (None, WD_COLOR_INDEX.YELLOW)
    assert "(en même temps)" in paragraphs[3].text and "(en même temps)" in paragraphs[4].text


@pytest.mark.req("TR-TEC-260.4", "TR-FUN-960.4")
def test_fixed_words_in_english_names_and_text_untouched() -> None:
    assert export(T, "txt", 0.6, "en").decode("utf-8") == (
        "[0:00] Léa: Bonjour tout le\n\n"
        "[0:04] Léa: monde\n\n"
        "[1:05] (at the same time)\n    Voix 2: oui\n    Léa: non\n"
    )
    assert "\nVoix 2: oui\nLéa: non\n" in export(T, "srt", 0.6, "en").decode("utf-8")
    assert "\nVoix 2: oui\nLéa: non\n" in export(T, "vtt", 0.6, "en").decode("utf-8")
    document = Document(io.BytesIO(export(T, "docx", 0.6, "en")))
    paragraphs = [p.text for p in document.paragraphs if p.text]
    assert paragraphs[0] == "Transcript: réunion.m4a"
    assert "(at the same time)" in paragraphs[3]
    assert export(T, "json", 0.6, "en") == export(T, "json", 0.6, "fr")


@pytest.mark.req("TR-FUN-760.2", "TR-FUN-760.1")
def test_json_round_trip() -> None:
    assert Transcript.model_validate_json(export(T, "json", 0.6)) == T


@pytest.mark.req("TR-FUN-770.1", "TR-FUN-770.2")
@pytest.mark.parametrize(
    ("original", "fmt", "name"),
    [
        ("reunion.m4a", "docx", "reunion-transcription.docx"),
        ("reunion.m4a", "srt", "reunion-transcription.srt"),
        ('a:b/c*?"<>|.mp3', "txt", "a_b_c______-transcription.txt"),
        ("sans-extension", "json", "sans-extension-transcription.json"),
    ],
)
def test_file_names(original: str, fmt: str, name: str) -> None:
    assert file_name(original, fmt) == name


@pytest.mark.req("TR-FUN-730.4")
def test_the_word_document_opens_in_libreoffice(tmp_path: Path) -> None:
    document = tmp_path / "reunion-transcription.docx"
    document.write_bytes(export(T, "docx", 0.6))
    opened = libreoffice_converts(document, tmp_path)
    if opened is None:
        pytest.skip("LibreOffice is not installed")
    assert opened
