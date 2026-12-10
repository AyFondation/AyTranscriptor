"""
version: 4
path: app/server/adapters/speech.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-120, TR-TEC-130, TR-TEC-140, TR-TEC-170, TR-TEC-180, TR-TEC-390,
              TR-TEC-410, TR-TEC-420
Description: the speech engines behind interfaces — faster-whisper (language detection and
             recognition, with a short punctuated prompt in the language), WhisperX
             (word alignment only), pyannote.audio 4 (who speaks when) — and the compute
             device. Models are loaded from their local snapshot directory only (pinned
             revision, never a download here). Telemetry of every library is turned off before
             any of them is imported, and every Hugging Face loader works from local files only
             (models are never downloaded while the application runs); tests use fakes.
"""

from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any, Protocol

from app.server.adapters import media
from app.server.config import apply_library_environment
from app.server.models.speech import (
    AsrSegment,
    AsrWord,
    Cancelled,
    Device,
    Diarization,
    OutOfMemory,
    SpeakerCount,
    Turn,
)

apply_library_environment()  # before any speech library is imported (TR-TEC-410/420)

Progress = Callable[[float], None]  # fraction of the recording done, 0-1
StopCheck = Callable[[], bool]  # True when the job must stop

# Fixed prompts (TR-TEC-120.4): punctuated and capitalised, no name, nothing of a recording.
PROMPTS = {
    "fr": "Bonjour. Oui, c'est ça : on commence maintenant, d'accord ?",
    "en": "Hello. Yes, that's right: we're starting now, all right?",
}
DETECTION_WINDOWS = 3  # passages of 30 s spread over the recording (TR-TEC-390.1)
WINDOW = 30 * media.SAMPLE_RATE


class LanguageDetector(Protocol):
    """The more probable of the candidate languages, or `None` without speech.

    Requirements: TR-TEC-390
    """

    def __call__(
        self, wav: Path, model: Path, device: Device, candidates: Sequence[str]
    ) -> str | None: ...


class Recognizer(Protocol):
    """Speech → segments of words with times and probabilities.

    Requirements: TR-TEC-120
    """

    def __call__(
        self,
        wav: Path,
        model: Path,
        language: str,
        device: Device,
        progress: Progress,
        stop: StopCheck,
    ) -> list[AsrSegment]: ...


class Aligner(Protocol):
    """Refined (start, end) per word, in order, `None` for a word that could not be aligned.

    Requirements: TR-TEC-130
    """

    def __call__(
        self,
        wav: Path,
        segments: Sequence[AsrSegment],
        model: Path,
        language: str,
        device: Device,
    ) -> list[tuple[float, float] | None]: ...


class Diarizer(Protocol):
    """Speech → speaker turns, with and without overlap.

    Requirements: TR-TEC-140
    """

    def __call__(
        self, wav: Path, count: SpeakerCount, model: Path, device: Device
    ) -> Diarization: ...


class DeviceUnavailable(RuntimeError):
    """`device=cuda` asked, but no CUDA GPU is usable (TR-TEC-170.3).

    Requirements: TR-TEC-170
    """


def disable_telemetry() -> None:
    """Turn off the telemetry of every library (environment, and pyannote's own switch).

    Requirements: TR-TEC-420
    """
    apply_library_environment()
    from pyannote.audio.telemetry import set_telemetry_metrics

    set_telemetry_metrics(False)


def select_device(setting: str) -> Device:
    """`auto`: CUDA when available, else CPU; `cuda` without CUDA raises.

    Requirements: TR-TEC-170
    """
    import torch

    cuda = torch.cuda.is_available()
    if setting == "cuda" and not cuda:
        raise DeviceUnavailable("device=cuda, but no CUDA GPU is available")
    if cuda and setting != "cpu":
        return Device("cuda", "float16", torch.cuda.get_device_name(0))
    return Device("cpu", "int8", "processeur")


def _samples(wav: Path) -> Any:
    """The decoded WAV as float samples in [-1, 1] (a 1-D torch tensor), for the engines:
    none of them decodes a file itself, so their own decoders (PyAV, torchcodec) never run."""
    import torch

    return torch.frombuffer(bytearray(media.pcm(wav)), dtype=torch.int16).float() / 32768.0


def _out_of_memory(error: BaseException) -> bool:
    return isinstance(error, MemoryError) or "out of memory" in str(error).lower()


class FasterWhisper:
    """Recognition with faster-whisper; the loaded model is kept for the next jobs.

    Requirements: TR-TEC-120, TR-TEC-170, TR-TEC-180, TR-TEC-410
    """

    def __init__(self) -> None:
        self._loaded: tuple[Path, Device, Any] | None = None

    def _model(self, model: Path, device: Device) -> Any:
        if self._loaded is None or self._loaded[:2] != (model, device):
            from faster_whisper import WhisperModel

            self._loaded = None  # free the previous model first
            loaded = WhisperModel(
                str(model),
                device=device.name,
                compute_type=device.compute_type,
                local_files_only=True,
            )
            self._loaded = (model, device, loaded)
        return self._loaded[2]

    def __call__(
        self,
        wav: Path,
        model: Path,
        language: str,
        device: Device,
        progress: Progress,
        stop: StopCheck,
    ) -> list[AsrSegment]:
        try:
            segments, info = self._model(model, device).transcribe(
                _samples(wav).numpy(),
                language=language,
                vad_filter=True,
                word_timestamps=True,
                condition_on_previous_text=False,  # TR-TEC-530
                initial_prompt=PROMPTS.get(language),  # TR-TEC-120.4
            )
            found = []
            for segment in segments:  # lazy: decoding happens while iterating
                if stop():
                    raise Cancelled
                found.append(
                    AsrSegment(
                        text=segment.text,
                        s=segment.start,
                        e=segment.end,
                        compression_ratio=segment.compression_ratio,
                        avg_logprob=segment.avg_logprob,
                        words=joined(
                            AsrWord(w.word, w.start, w.end, w.probability)
                            for w in segment.words or []
                        ),
                    )
                )
                if info.duration:
                    progress(min(1.0, segment.end / info.duration))
            return found
        except (RuntimeError, MemoryError) as e:
            if _out_of_memory(e):
                raise OutOfMemory(str(e)) from e
            raise

    def detect(
        self, wav: Path, model: Path, device: Device, candidates: Sequence[str]
    ) -> str | None:
        """The candidate language with the highest probability summed over several passages
        of the recording; `None` when no passage holds speech.

        Requirements: TR-TEC-390
        """
        samples = _samples(wav).numpy()
        whisper = self._model(model, device)
        totals = dict.fromkeys(candidates, 0.0)
        for start, end in windows(len(samples)):
            try:
                _, _, probabilities = whisper.detect_language(samples[start:end], vad_filter=True)
            except (ValueError, IndexError, RuntimeError):  # no speech left after the VAD
                continue
            for language, probability in probabilities:
                if language in totals:
                    totals[language] += probability
        best = max(totals, key=lambda language: totals[language], default=None)
        return best if best is not None and totals[best] > 0 else None


def windows(samples: int) -> list[tuple[int, int]]:
    """Start and end (in samples) of the passages listened to for detection: up to
    `DETECTION_WINDOWS` passages of 30 s spread evenly over the recording.

    Requirements: TR-TEC-390
    """
    if samples <= WINDOW:
        return [(0, samples)]
    count = min(DETECTION_WINDOWS, samples // WINDOW)
    step = (samples - WINDOW) // max(1, count - 1) if count > 1 else 0
    return [(i * step, i * step + WINDOW) for i in range(count)]


def joined(pieces: Iterable[AsrWord]) -> tuple[AsrWord, ...]:
    """Whole words: faster-whisper starts a new word with a space and may cut one word in
    pieces (« qu » + « 'il », « eau » + « -de » + « -vie »); a piece without a leading space is
    glued to the word before it (start of the first piece, end of the last, lowest probability).

    Requirements: TR-TEC-120
    """
    words: list[AsrWord] = []
    for piece in pieces:
        if words and piece.w and not piece.w[0].isspace():
            last = words[-1]
            words[-1] = AsrWord(last.w + piece.w, last.s, piece.e, min(last.p, piece.p))
        else:
            words.append(piece)
    return tuple(words)


class WhisperXAligner:
    """Forced alignment with WhisperX's alignment API only (TR-TEC-130.1).

    Requirements: TR-TEC-130, TR-TEC-410
    """

    def __init__(self) -> None:
        self._loaded: tuple[Path, str, Any, dict[str, Any]] | None = None

    def __call__(
        self,
        wav: Path,
        segments: Sequence[AsrSegment],
        model: Path,
        language: str,
        device: Device,
    ) -> list[tuple[float, float] | None]:
        from whisperx.alignment import align, load_align_model

        words = [w for segment in segments for w in segment.words]
        if not words:
            return []
        if self._loaded is None or self._loaded[:2] != (model, device.name):
            self._loaded = None
            loaded, metadata = load_align_model(
                language, device.name, model_name=str(model), model_cache_only=True
            )
            self._loaded = (model, device.name, loaded, metadata)
        _, _, loaded, metadata = self._loaded
        result = align(
            [{"text": s.text, "start": s.s, "end": s.e} for s in segments],
            loaded,
            metadata,
            _samples(wav).numpy(),
            device.name,
        )
        aligned = [w for segment in result["segments"] for w in segment.get("words", [])]
        return pair(words, aligned)


def _token(text: str) -> str:
    return "".join(c for c in text.lower() if c.isalnum())


def pair(
    words: Sequence[AsrWord], aligned: Sequence[dict[str, Any]]
) -> list[tuple[float, float] | None]:
    """Times of the aligned words given back to the recognised ones, word by word: WhisperX may
    split or merge a few words, so the two lists are matched as sequences of normalised words;
    a word without an identical counterpart, or whose counterpart has no time, keeps its ASR
    times (None).

    Requirements: TR-TEC-130
    """
    from difflib import SequenceMatcher

    times: list[tuple[float, float] | None] = [None] * len(words)
    left = [_token(w.w) for w in words]
    right = [_token(str(a.get("word", ""))) for a in aligned]
    matcher = SequenceMatcher(None, left, right, autojunk=False)
    for tag, i1, i2, j1, _ in matcher.get_opcodes():
        if tag != "equal":
            continue
        for k in range(i2 - i1):
            a = aligned[j1 + k]
            if "start" in a and "end" in a:
                times[i1 + k] = (float(a["start"]), float(a["end"]))
    return times


class PyannoteDiarizer:
    """Diarization with pyannote.audio 4 (both outputs used, TR-TEC-140.2).

    Requirements: TR-TEC-140, TR-TEC-420
    """

    def __init__(self) -> None:
        self._loaded: tuple[Path, str, Any] | None = None

    def __call__(self, wav: Path, count: SpeakerCount, model: Path, device: Device) -> Diarization:
        disable_telemetry()
        if self._loaded is None or self._loaded[:2] != (model, device.name):
            import torch
            from pyannote.audio import Pipeline

            self._loaded = None
            pipeline = Pipeline.from_pretrained(str(model))
            if pipeline is None:
                raise RuntimeError(f"pyannote could not load {model}")
            pipeline.to(torch.device(device.name))
            self._loaded = (model, device.name, pipeline)
        try:
            # DiarizeOutput: speaker_diarization (overlap-aware) and exclusive_speaker_diarization
            audio = {"waveform": _samples(wav).unsqueeze(0), "sample_rate": media.SAMPLE_RATE}
            output: Any = self._loaded[2](
                audio, num_speakers=count.exact, min_speakers=count.minimum
            )
        except (RuntimeError, MemoryError) as e:
            if _out_of_memory(e):
                raise OutOfMemory(str(e)) from e
            raise
        return Diarization(
            turns=_turns(output.speaker_diarization),
            exclusive=_turns(output.exclusive_speaker_diarization),
        )


def _turns(annotation: Any) -> tuple[Turn, ...]:
    return tuple(
        Turn(str(label), float(segment.start), float(segment.end))
        for segment, _, label in annotation.itertracks(yield_label=True)
    )
