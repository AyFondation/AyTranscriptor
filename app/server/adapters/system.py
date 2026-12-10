"""
version: 1
path: app/server/adapters/system.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-690
Description: versions and licences of the system components the application runs (ffmpeg),
             read from the programs themselves.
"""

import re
import shutil
import subprocess
from collections.abc import Callable
from typing import NamedTuple


class Program(NamedTuple):
    """Version and SPDX licence of an installed program.

    Requirements: TR-TEC-690
    """

    version: str
    licence: str


ProgramProbe = Callable[[], Program | None]
_FFMPEG_VERSION = re.compile(r"^ffmpeg version (\S+)")


def ffmpeg_licence(configuration: str) -> str:
    """Licence of an ffmpeg build from its configure options (FFmpeg's LICENSE.md): LGPL
    unless built with `--enable-gpl`, version 3 with `--enable-version3`.

    Requirements: TR-TEC-690
    """
    options = configuration.split()
    family = "GPL" if "--enable-gpl" in options else "LGPL"
    version = "3.0" if "--enable-version3" in options else ("2.0" if family == "GPL" else "2.1")
    return f"{family}-{version}-or-later"


def ffmpeg() -> Program | None:
    """ffmpeg on PATH: version and licence from `ffmpeg -version`; None when absent.

    Requirements: TR-TEC-690
    """
    program = shutil.which("ffmpeg")
    if program is None:
        return None
    try:
        done = subprocess.run(  # absolute path found on PATH, fixed arguments, no shell
            [program, "-version"], capture_output=True, text=True, timeout=10, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    match = _FFMPEG_VERSION.match(done.stdout)
    if match is None:
        return None
    configuration = next(
        (line for line in done.stdout.splitlines() if line.startswith("configuration:")), ""
    )
    return Program(match.group(1), ffmpeg_licence(configuration))
