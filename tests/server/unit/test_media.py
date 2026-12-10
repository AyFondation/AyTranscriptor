"""
version: 2
path: tests/server/unit/test_media.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-110, TR-TEC-460, TR-FUN-120
Description: decoding with ffmpeg — mono 16 kHz 16-bit WAV of the right duration, video
             accepted (first audio track), a file without audio refused with a typed error,
             ffmpeg always called with an argument list.
"""

import subprocess
import wave
from pathlib import Path
from typing import Any

import pytest

from app.server.adapters import media
from tests.server.fakes import tone, video

pytestmark = pytest.mark.unit


@pytest.mark.req("TR-TEC-110.1")
def test_decoded_wav_is_mono_16_khz_16_bit_with_the_source_duration(tmp_path: Path) -> None:
    seconds = media.decode(tone(tmp_path / "in.wav", seconds=2.5), tmp_path / "audio.wav")
    with wave.open(str(tmp_path / "audio.wav"), "rb") as audio:
        assert (audio.getnchannels(), audio.getframerate(), audio.getsampwidth()) == (1, 16000, 2)
    assert abs(seconds - 2.5) <= 0.05


@pytest.mark.req("TR-TEC-110.3")
def test_a_video_is_accepted_and_its_audio_track_decoded(tmp_path: Path) -> None:
    source = video(tmp_path / "film.mp4")
    assert media.has_audio(source)
    assert abs(media.decode(source, tmp_path / "audio.wav") - 1.0) <= 0.05


@pytest.mark.req("TR-TEC-110.2", "TR-FUN-120.3")
def test_a_file_without_audio_is_refused(tmp_path: Path) -> None:
    source = tmp_path / "notes.txt"
    source.write_text("pas un enregistrement", encoding="utf-8")
    assert not media.has_audio(source)
    with pytest.raises(media.DecodeError):
        media.decode(source, tmp_path / "audio.wav")


@pytest.mark.req("TR-TEC-110.2", "TR-TEC-460.3")
def test_ffmpeg_is_called_with_an_argument_list_and_no_shell(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[Any, dict[str, Any]]] = []
    real = subprocess.run

    def spy(args: Any, **kwargs: Any) -> Any:
        calls.append((args, kwargs))
        return real(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", spy)
    source = tone(tmp_path / "a b; rm -rf x.wav")  # a hostile name stays one argument
    media.has_audio(source)
    media.decode(source, tmp_path / "audio.wav")
    assert len(calls) == 2
    for args, kwargs in calls:
        assert isinstance(args, list) and str(source) in args
        assert not kwargs.get("shell", False)


@pytest.mark.req("TR-TEC-110.2")
def test_an_unreadable_wav_raises_the_typed_error(tmp_path: Path) -> None:
    broken = tmp_path / "audio.wav"
    broken.write_bytes(b"RIFF....")
    with pytest.raises(media.DecodeError):
        media.duration(broken)


@pytest.mark.req("TR-TEC-110.1", "TR-TEC-110.2")
def test_the_samples_of_a_decoded_wav_are_read_and_another_wav_is_refused(tmp_path: Path) -> None:
    wav = tmp_path / "audio.wav"
    media.decode(tone(tmp_path / "in.wav", seconds=0.5), wav)
    assert len(media.pcm(wav)) == 2 * media.SAMPLE_RATE // 2  # 0.5 s, 16-bit mono
    with pytest.raises(media.DecodeError, match="not the mono 16 kHz"):
        media.pcm(tone(tmp_path / "stereo.wav", seconds=0.1))
    with pytest.raises(media.DecodeError):
        media.pcm(_garbage(tmp_path))


def _garbage(tmp_path: Path) -> Path:
    path = tmp_path / "garbage.wav"
    path.write_bytes(b"RIFF not a wav")
    return path
