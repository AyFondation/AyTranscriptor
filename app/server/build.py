"""
version: 5
path: app/server/build.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-670, TR-TEC-690, TR-TEC-140, TR-TEC-410, TR-FUN-190
Description: commands run while building the image (docker/Dockerfile) and by `make models`
             for a direct run, never by the server:
               python -m app.server.build models [dir]   every catalogue model, pinned revision,
                                                         into dir (default: models_dir)
               python -m app.server.build sbom <file>    CycloneDX inventory of the image
               python -m app.server.build example-audio  the sound of the example and its word
                                                         times (`make example-audio`; needs
                                                         piper-tts and the alignment models)
             The Hugging Face token comes from Settings (secret file `HF_TOKEN`, a build secret
             mounted for the download step only); it is never printed. A missing or refused
             token stops the download with a clear message (TR-TEC-140.3).
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from app.server.adapters import hub, system
from app.server.adapters.hub import AccessDenied, Downloader
from app.server.adapters.system import ProgramProbe
from app.server.config import (
    CATALOGUE_FILE,
    EXAMPLE_FILE,
    PYPROJECT_FILE,
    UI_DIR,
    Settings,
    get_settings,
)
from app.server.models.catalogue import Catalogue, load_catalogue
from app.server.services.inventory import build_about, cyclonedx
from app.server.services.models import fetch_all, snapshot_dir

EXAMPLE_DIR = UI_DIR / "example"


def _example_audio(settings: Settings, catalogue: Catalogue) -> None:
    from app.server.adapters import voice
    from app.server.adapters.speech import WhisperXAligner, disable_telemetry
    from app.server.models.speech import AsrSegment, Device
    from app.server.services.example import ExampleBuilder, write_example

    disable_telemetry()
    script = json.loads((EXAMPLE_DIR / "script.json").read_text(encoding="utf-8"))
    cache = settings.models_dir / "piper-voices"
    voices = {
        lang: {
            name: voice.fetch_voice(v["dataset"], v["revision"], m["model"], cache)
            for name, m in v["models"].items()
        }
        for lang, v in script["voices"].items()
    }
    aligner, device = WhisperXAligner(), Device("cpu", "int8")

    def align(
        wav: Path, segments: Sequence[AsrSegment], lang: str
    ) -> list[tuple[float, float] | None]:
        entry = catalogue.default("alignment", "en" if lang == "en" else "fr")
        return aligner(wav, segments, snapshot_dir(settings.models_dir, entry), lang, device)

    example = write_example(
        EXAMPLE_DIR / "script.json",
        EXAMPLE_DIR,
        UI_DIR / "js" / "example-data.js",
        ExampleBuilder(voice.PiperSynthesizer(), align, voices),
        voice.piper_version(),
    )
    for lang in script["lines"]:
        size = (EXAMPLE_DIR / f"{lang}.ogg").stat().st_size
        print(f"example {lang}: {example[lang]['duration']} s, {size} bytes")


def main(
    argv: Sequence[str] | None = None,
    settings: Settings | None = None,
    download: Downloader = hub.download,
    ffmpeg: ProgramProbe = system.ffmpeg,
) -> int:
    """Run one build command; tests inject settings and fakes of the download and ffmpeg.

    Requirements: TR-TEC-670, TR-TEC-690, TR-TEC-140, TR-FUN-190
    """
    parser = argparse.ArgumentParser(prog="python -m app.server.build")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("models", help="download every catalogue model").add_argument(
        "target", type=Path, nargs="?", help="default: the models_dir setting"
    )
    commands.add_parser("sbom", help="write the CycloneDX inventory").add_argument(
        "target", type=Path
    )
    commands.add_parser("example-audio", help="build the sound of the example")
    arguments = parser.parse_args(argv)
    catalogue = load_catalogue(CATALOGUE_FILE)
    if arguments.command == "models":
        settings = settings or get_settings()
        token = settings.hf_token.get_secret_value() if settings.hf_token else None
        try:
            target = arguments.target or settings.models_dir
            snapshots = fetch_all(catalogue, target, download, token)
        except AccessDenied as e:
            print(
                f"Hugging Face refused the download of {e}: put a read token in "
                "secrets/HF_TOKEN and accept the conditions of the model on its page.",
                file=sys.stderr,
            )
            return 1
        for snapshot in snapshots:
            print(f"model {snapshot}")
    elif arguments.command == "example-audio":
        _example_audio(settings or get_settings(), catalogue)
    else:
        about = build_about(PYPROJECT_FILE, catalogue, ffmpeg(), EXAMPLE_FILE)
        arguments.target.write_text(json.dumps(cyclonedx(about), indent=2) + "\n", "utf-8")
        print(f"sbom {arguments.target}: {len(about.components)} components")
    return 0


if __name__ == "__main__":
    sys.exit(main())
