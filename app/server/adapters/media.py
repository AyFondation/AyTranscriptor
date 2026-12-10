"""
version: 3
path: app/server/adapters/media.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-110, TR-TEC-460, TR-FUN-120, TR-FUN-190
Description: ffmpeg — check that an upload holds audio, decode it into the mono 16 kHz 16-bit
             WAV the pipeline reads (first audio track only, video accepted), measure its
             duration and read its samples, which are handed to the speech engines in memory
             (they never decode files themselves); encode the sound of the example (Opus).
             Always an argument list, never a shell.
"""

import shutil
import subprocess
import wave
from pathlib import Path

SAMPLE_RATE = 16_000
_TIMEOUT = 6 * 3600  # seconds: a very long recording on a slow machine


class DecodeError(RuntimeError):
    """ffmpeg cannot read the file as audio (TR-FUN-120.3, error `undecodable`).

    Requirements: TR-TEC-110
    """


def _ffmpeg() -> str:
    program = shutil.which("ffmpeg")
    if program is None:
        raise DecodeError("ffmpeg is not installed")
    return program


def has_audio(source: Path) -> bool:
    """True when ffmpeg finds an audio track it can decode (reads the first second only).

    Requirements: TR-TEC-110, TR-FUN-120
    """
    result = subprocess.run(
        [
            _ffmpeg(),
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(source),
            "-map",
            "0:a:0",
            "-t",
            "1",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        timeout=120,
        check=False,
    )
    return result.returncode == 0


def decode(source: Path, target: Path) -> float:
    """Decode the first audio track of `source` into `target` (WAV, mono, 16 kHz, 16-bit);
    returns its duration in seconds.

    Requirements: TR-TEC-110, TR-TEC-460
    """
    result = subprocess.run(
        [
            _ffmpeg(),
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(source),
            "-map",
            "0:a:0",
            "-ac",
            "1",
            "-ar",
            str(SAMPLE_RATE),
            "-c:a",
            "pcm_s16le",
            "-f",
            "wav",
            str(target),
        ],
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
        check=False,
    )
    if result.returncode != 0 or not target.is_file():
        raise DecodeError(result.stderr.strip()[-500:] or "ffmpeg failed")
    return duration(target)


def duration(wav: Path) -> float:
    """Duration of a WAV file, from its header.

    Requirements: TR-TEC-110
    """
    try:
        with wave.open(str(wav), "rb") as audio:
            return audio.getnframes() / audio.getframerate()
    except (wave.Error, EOFError) as e:
        raise DecodeError(f"unreadable WAV: {e}") from e


def pcm(wav: Path) -> bytes:
    """The 16-bit samples of a decoded WAV (mono 16 kHz, as `decode` writes it).

    Requirements: TR-TEC-110
    """
    try:
        with wave.open(str(wav), "rb") as audio:
            if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (
                1,
                2,
                SAMPLE_RATE,
            ):
                raise DecodeError(f"{wav.name}: not the mono 16 kHz 16-bit WAV of decode")
            return audio.readframes(audio.getnframes())
    except (wave.Error, EOFError) as e:
        raise DecodeError(f"unreadable WAV: {e}") from e


def encode_voice(wav: Path, target: Path) -> None:
    """Encode speech for the browser: Ogg Opus, mono, 24 kbit/s (the example, TR-FUN-190.5).

    Requirements: TR-FUN-190
    """
    result = subprocess.run(
        [
            _ffmpeg(),
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(wav),
            "-ac",
            "1",
            "-c:a",
            "libopus",
            "-b:a",
            "24k",
            "-map_metadata",
            "-1",
            "-fflags",
            "+bitexact",
            str(target),
        ],
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
        check=False,
    )
    if result.returncode != 0 or not target.is_file():
        raise DecodeError(result.stderr.strip()[-500:] or "ffmpeg failed")
