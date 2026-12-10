"""
version: 5
path: tests/server/unit/test_speech_adapters.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-120, TR-TEC-130, TR-TEC-140, TR-TEC-170, TR-TEC-180, TR-TEC-410,
              TR-TEC-420, TR-TEC-720, TR-TEC-390
Description: the speech adapters against the installed libraries, their model loaders replaced
             by doubles (no model is loaded) — recognition options, words, alignment pairing,
             only WhisperX's alignment API, pyannote's two outputs, local files only, no
             telemetry, device selection; the application's real runtime uses these adapters,
             never a fake. The engines receive the decoded samples in memory, never a file to
             decode themselves (their decoders broke with the installed PyAV, found with the
             real models).
"""

import dataclasses
import os
import re
import wave
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from typing import Any, ClassVar

import faster_whisper
import pyannote.audio
import pytest
import torch
import whisperx.alignment

from app.server.adapters import media, speech
from app.server.config import LIBRARY_ENVIRONMENT, REPO_ROOT
from app.server.main import real_runtime
from app.server.models.speech import AsrSegment, AsrWord, Cancelled, SpeakerCount
from tests.helpers import make_settings
from tests.server.fakes import CPU, SEGMENTS

pytestmark = pytest.mark.unit

FRAMES = 1600  # 0.1 s at 16 kHz


def decoded(tmp_path: Path) -> Path:
    """A WAV as `media.decode` writes it: mono, 16 kHz, 16-bit; a ramp of samples."""
    path = tmp_path / "audio.wav"
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16_000)
        out.writeframes(
            b"".join(int(n * 10).to_bytes(2, "little", signed=True) for n in range(FRAMES))
        )
    return path


class _WhisperModel:
    created: ClassVar[dict[str, Any]] = {}
    options: ClassVar[dict[str, Any]] = {}
    audio: ClassVar[Any] = None

    def __init__(self, path: str, **kwargs: Any) -> None:
        _WhisperModel.created = {"path": path, **kwargs}

    def transcribe(self, audio: Any, **kwargs: Any) -> tuple[Any, Any]:
        _WhisperModel.options = kwargs
        _WhisperModel.audio = audio
        word = SimpleNamespace(word=" Bonjour", start=0.1, end=0.5, probability=0.93)
        segments = [
            SimpleNamespace(
                text=" Bonjour",
                start=0.1,
                end=0.5,
                compression_ratio=1.2,
                avg_logprob=-0.1,
                words=[word],
            )
        ] * 3
        return iter(segments), SimpleNamespace(duration=1.0)


@pytest.fixture
def whisper(monkeypatch: pytest.MonkeyPatch) -> type[_WhisperModel]:
    monkeypatch.setattr(faster_whisper, "WhisperModel", _WhisperModel)
    return _WhisperModel


@pytest.mark.req("TR-TEC-120.2", "TR-TEC-120.3", "TR-TEC-410.1")
def test_recognition_options_words_and_local_model(
    whisper: type[_WhisperModel], tmp_path: Path
) -> None:
    seen: list[float] = []
    segments = speech.FasterWhisper()(
        decoded(tmp_path), tmp_path / "model", "fr", CPU, seen.append, lambda: False
    )
    assert whisper.audio.dtype.name == "float32" and whisper.audio.shape == (FRAMES,)
    assert whisper.audio[1] == pytest.approx(10 / 32768)  # samples in [-1, 1], not a path
    assert whisper.created == {
        "path": str(tmp_path / "model"),
        "device": "cpu",
        "compute_type": "int8",
        "local_files_only": True,
    }
    assert whisper.options["vad_filter"] is True
    assert whisper.options["word_timestamps"] is True
    assert whisper.options["condition_on_previous_text"] is False
    assert whisper.options["language"] == "fr"
    assert whisper.options["initial_prompt"] == speech.PROMPTS["fr"]
    assert segments[0].words == (AsrWord(" Bonjour", 0.1, 0.5, 0.93),)
    assert seen and seen[-1] == 0.5


@pytest.mark.req("TR-TEC-120.4")
@pytest.mark.static
def test_the_prompts_are_punctuated_sentences_without_names() -> None:
    assert set(speech.PROMPTS) == {"fr", "en"}
    for prompt in speech.PROMPTS.values():
        assert prompt[0].isupper() and prompt[-1] in ".?!"
        assert sum(c in ".,:?!" for c in prompt) >= 3
        words = prompt.split()
        capitals = [w for before, w in pairwise(words) if w[0].isupper()]
        sentence_starts = [w for before, w in pairwise(words) if before[-1] in ".?!"]
        assert capitals == sentence_starts  # a capital only starts a sentence: no name


@pytest.mark.req("TR-TEC-390.1")
def test_detection_listens_to_several_passages_spread_over_the_recording() -> None:
    minute = 60 * 16_000
    assert speech.windows(10 * 16_000) == [(0, 10 * 16_000)]
    spread = speech.windows(10 * minute)
    assert len(spread) == speech.DETECTION_WINDOWS
    assert spread[0][0] == 0 and spread[-1][1] == 10 * minute
    assert all(e - s == speech.WINDOW for s, e in spread)


@pytest.mark.req("TR-TEC-390.1", "TR-TEC-390.2")
def test_detection_keeps_the_more_probable_candidate_over_the_passages(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    answers: list[Any] = [
        [("en", 0.6), ("fr", 0.3), ("de", 0.1)],  # an English quotation first
        ValueError("no speech"),
        [("fr", 0.9), ("en", 0.05)],
    ]

    class _Model:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def detect_language(self, audio: Any, vad_filter: bool) -> tuple[str, float, Any]:
            assert vad_filter is True
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer[0][0], answer[0][1], answer

    monkeypatch.setattr(faster_whisper, "WhisperModel", _Model)
    monkeypatch.setattr(speech, "windows", lambda samples: [(0, 1), (1, 2), (2, 3)])
    wav = decoded(tmp_path)
    assert speech.FasterWhisper().detect(wav, tmp_path, CPU, ("fr", "en")) == "fr"
    answers.extend([ValueError("no speech")] * 3)
    assert speech.FasterWhisper().detect(wav, tmp_path, CPU, ("fr", "en")) is None


@pytest.mark.req("TR-TEC-120.3")
def test_pieces_of_a_word_are_glued_into_the_whole_word() -> None:
    pieces = [
        AsrWord(" ce", 0.0, 0.2, 0.9),
        AsrWord(" qu", 0.2, 0.3, 0.8),
        AsrWord("'il", 0.3, 0.5, 0.6),
        AsrWord(" eau", 0.6, 0.8, 0.9),
        AsrWord("-de", 0.8, 0.9, 0.7),
        AsrWord("-vie", 0.9, 1.2, 0.95),
    ]
    assert speech.joined(pieces) == (
        AsrWord(" ce", 0.0, 0.2, 0.9),
        AsrWord(" qu'il", 0.2, 0.5, 0.6),
        AsrWord(" eau-de-vie", 0.6, 1.2, 0.7),
    )
    assert speech.joined([AsrWord("Bonjour", 0, 1, 0.5)]) == (AsrWord("Bonjour", 0, 1, 0.5),)


@pytest.mark.req("TR-TEC-180.3")
def test_recognition_stops_between_segments(whisper: type[_WhisperModel], tmp_path: Path) -> None:
    with pytest.raises(Cancelled):
        speech.FasterWhisper()(decoded(tmp_path), tmp_path, "fr", CPU, lambda f: None, lambda: True)


@pytest.mark.req("TR-TEC-130.1", "TR-TEC-130.2", "TR-TEC-410.1")
def test_alignment_pairs_words_or_keeps_recognition_times(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    loaded: dict[str, Any] = {}

    def load(language: str, device: str, **kwargs: Any) -> tuple[str, dict[str, str]]:
        loaded.update(language=language, device=device, **kwargs)
        return "model", {"language": language}

    results: list[list[dict[str, Any]]] = [
        [
            {"word": "Bonjour", "start": 0.0, "end": 0.4},
            {"word": "à"},
            {"word": "tous.", "start": 0.7, "end": 1.1},
        ],
        [{"word": "Bonjour", "start": 0.0, "end": 0.4}],  # words missing: those keep theirs
    ]
    monkeypatch.setattr(whisperx.alignment, "load_align_model", load)
    monkeypatch.setattr(
        whisperx.alignment, "align", lambda *a, **k: {"segments": [{"words": results.pop(0)}]}
    )
    aligner = speech.WhisperXAligner()
    segments = SEGMENTS[:1]
    wav = decoded(tmp_path)
    assert aligner(wav, segments, tmp_path / "w2v", "fr", CPU) == [
        (0.0, 0.4),
        None,
        (0.7, 1.1),
    ]
    assert loaded == {
        "language": "fr",
        "device": "cpu",
        "model_name": str(tmp_path / "w2v"),
        "model_cache_only": True,
    }
    assert aligner(wav, segments, tmp_path / "w2v", "fr", CPU) == [(0.0, 0.4), None, None]
    assert aligner(wav, [AsrSegment("", 0, 0, 1, 0, ())], tmp_path, "fr", CPU) == []


@pytest.mark.req("TR-TEC-130.2")
def test_words_split_or_merged_by_the_alignment_keep_their_times_the_others_are_paired() -> None:
    words = [AsrWord(t, n, n + 0.5, 0.9) for n, t in enumerate([" Ah,", " l'avoir", " vu", " là."])]
    aligned: list[dict[str, Any]] = [
        {"word": "Ah", "start": 0.1, "end": 0.4},
        {"word": "l'", "start": 1.0, "end": 1.1},  # split in two
        {"word": "avoir", "start": 1.1, "end": 1.4},
        {"word": "vu", "start": 2.1, "end": 2.4},
        {"word": "là."},  # no time
    ]
    assert speech.pair(words, aligned) == [(0.1, 0.4), None, (2.1, 2.4), None]
    assert speech.pair(words, []) == [None] * 4


@pytest.mark.req("TR-TEC-130.1")
@pytest.mark.static  # reads the application's sources
def test_only_the_alignment_api_of_whisperx_is_imported() -> None:
    imports = [
        line.strip()
        for path in (REPO_ROOT / "app").rglob("*.py")
        for line in path.read_text("utf-8").splitlines()
        if re.match(r"\s*(from|import) whisperx\b", line)
    ]
    assert imports and all(line.startswith("from whisperx.alignment import") for line in imports)


class _Annotation:
    def __init__(self, *tracks: tuple[float, float, str]) -> None:
        self.tracks = tracks

    def itertracks(self, yield_label: bool) -> Any:
        return ((SimpleNamespace(start=s, end=e), None, who) for s, e, who in self.tracks)


@pytest.mark.req("TR-TEC-140.2", "TR-TEC-410.1", "TR-TEC-420.1")
def test_diarization_uses_both_outputs_of_a_local_pipeline(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: dict[str, Any] = {}

    class _Pipeline:
        def to(self, device: torch.device) -> None:
            calls["device"] = device.type

        def __call__(self, audio: dict[str, Any], **kwargs: Any) -> Any:
            calls["metrics"] = os.environ["PYANNOTE_METRICS_ENABLED"]
            calls["audio"] = (tuple(audio["waveform"].shape), audio["sample_rate"])
            calls.update(kwargs)
            return SimpleNamespace(
                speaker_diarization=_Annotation((0, 2, "A"), (1, 3, "B")),
                exclusive_speaker_diarization=_Annotation((0, 1.5, "A"), (1.5, 3, "B")),
            )

    def from_pretrained(checkpoint: str, **kwargs: Any) -> _Pipeline:
        calls["checkpoint"] = checkpoint
        return _Pipeline()

    monkeypatch.setattr(pyannote.audio.Pipeline, "from_pretrained", from_pretrained)
    wav = decoded(tmp_path)
    result = speech.PyannoteDiarizer()(wav, SpeakerCount(minimum=5), tmp_path / "pya", CPU)
    assert calls == {
        "audio": ((1, FRAMES), 16_000),  # in memory: pyannote decodes no file
        "checkpoint": str(tmp_path / "pya"),
        "device": "cpu",
        "metrics": "false",
        "num_speakers": None,
        "min_speakers": 5,
    }
    assert [(t.speaker, t.s, t.e) for t in result.turns] == [("A", 0, 2), ("B", 1, 3)]
    assert [(t.speaker, t.e) for t in result.exclusive] == [("A", 1.5), ("B", 3)]


@pytest.mark.static
@pytest.mark.req("TR-TEC-140.2")
def test_the_installed_pyannote_has_the_two_outputs_used() -> None:
    from pyannote.audio.pipelines.speaker_diarization import DiarizeOutput

    names = {f.name for f in dataclasses.fields(DiarizeOutput)}
    assert {"speaker_diarization", "exclusive_speaker_diarization"} <= names


@pytest.mark.req("TR-TEC-420.1", "TR-TEC-410.1")
def test_telemetry_is_off_and_loaders_local_before_any_model_loads() -> None:
    from pyannote.audio.telemetry.metrics import is_metrics_enabled

    speech.disable_telemetry()
    assert {k: os.environ[k] for k in LIBRARY_ENVIRONMENT} == LIBRARY_ENVIRONMENT
    assert os.environ["HF_HUB_DISABLE_TELEMETRY"] == "1"
    assert is_metrics_enabled() is False


@pytest.mark.req("TR-TEC-170.1", "TR-TEC-170.2", "TR-TEC-170.3")
@pytest.mark.parametrize(
    ("cuda", "setting", "expected"),
    [
        (True, "auto", ("cuda", "float16")),
        (False, "auto", ("cpu", "int8")),
        (True, "cpu", ("cpu", "int8")),
        (True, "cuda", ("cuda", "float16")),
        (False, "cuda", None),
    ],
)
def test_device_selection(
    monkeypatch: pytest.MonkeyPatch, cuda: bool, setting: str, expected: tuple[str, str] | None
) -> None:
    monkeypatch.setattr(torch.cuda, "is_available", lambda: cuda)
    monkeypatch.setattr(torch.cuda, "get_device_name", lambda index: "GPU test")
    if expected is None:
        with pytest.raises(speech.DeviceUnavailable):
            speech.select_device(setting)
    else:
        device = speech.select_device(setting)
        assert (device.name, device.compute_type) == expected


@pytest.mark.req("TR-TEC-170.3")
def test_device_cuda_without_cuda_stops_the_start_up(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    with pytest.raises(speech.DeviceUnavailable):
        real_runtime(make_settings(tmp_path, device="cuda"))


@pytest.mark.req("TR-TEC-720.1", "TR-TEC-170.2")
def test_the_real_runtime_uses_the_real_adapters(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    runtime = real_runtime(make_settings(tmp_path))
    assert isinstance(runtime.engines.recognize, speech.FasterWhisper)
    assert isinstance(runtime.engines.align, speech.WhisperXAligner)
    assert isinstance(runtime.engines.diarize, speech.PyannoteDiarizer)
    assert (runtime.engines.decode, runtime.has_audio) == (media.decode, media.has_audio)
    assert runtime.device() is runtime.device()  # chosen once
    assert (runtime.device().name, runtime.device().compute_type) == ("cpu", "int8")
