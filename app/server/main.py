"""
version: 10
path: app/server/main.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-280, TR-TEC-290, TR-TEC-370, TR-TEC-690, TR-TEC-720, TR-TEC-750, TR-FUN-270,
  TR-FUN-950, TR-TEC-170, TR-TEC-180, TR-TEC-460, TR-FUN-970, TR-FUN-190
Description: FastAPI application factory. Serves the API under /api and the web UI
             (app/ui) at /. Built through create_app(settings) so tests inject their
             own Settings; run with `python -m app.server`. The model catalogue is read
             and the settings checked against it before the app exists; the inventory
             of what the application runs is computed once, at start-up. The job worker runs
             with the real speech engines unless tests inject fakes (`runtime`). The UI files
             are served `no-cache`, so a browser never mixes old and new scripts.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import cache
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.types import Scope

from app.server.adapters import media, speech
from app.server.adapters.system import ProgramProbe
from app.server.adapters.system import ffmpeg as ffmpeg_probe
from app.server.api import about as about_api
from app.server.api import jobs as jobs_api
from app.server.api import models as models_api
from app.server.config import (
    CATALOGUE_FILE,
    EXAMPLE_FILE,
    PYPROJECT_FILE,
    UI_DIR,
    Settings,
    get_settings,
)
from app.server.models.catalogue import load_catalogue
from app.server.models.speech import Device
from app.server.pipeline.process import Engines
from app.server.services.inventory import build_about, cyclonedx
from app.server.services.jobs import JobService, Runtime
from app.server.services.models import ModelService


def real_runtime(settings: Settings) -> Runtime:
    """The real engines and programs; `device=cuda` without CUDA stops the start-up.

    Requirements: TR-TEC-170, TR-TEC-720
    """
    if settings.device == "cuda":
        speech.select_device("cuda")  # raises DeviceUnavailable (TR-TEC-170.3)

    @cache
    def device() -> Device:
        return speech.select_device(settings.device)

    recognizer = speech.FasterWhisper()  # detection and recognition share the loaded model
    return Runtime(
        engines=Engines(
            decode=media.decode,
            detect=recognizer.detect,
            recognize=recognizer,
            align=speech.WhisperXAligner(),
            diarize=speech.PyannoteDiarizer(),
        ),
        device=device,
        has_audio=media.has_audio,
    )


class UiFiles(StaticFiles):
    """The UI files, which the browser checks with the server before reusing its copy, so
    that after an update it never runs an old script beside a new one.

    Requirements: TR-FUN-970
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        """The file, marked `Cache-Control: no-cache` (an unchanged file still answers 304).

        Requirements: TR-FUN-970
        """
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


def create_app(
    settings: Settings | None = None,
    catalogue_file: Path = CATALOGUE_FILE,
    ffmpeg: ProgramProbe = ffmpeg_probe,
    runtime: Runtime | None = None,
) -> FastAPI:
    """The application: `/api` routes, the UI at `/`, storage directories created at start-up.
    Tests inject their own settings and fakes of the external programs (`ffmpeg`). An
    invalid catalogue or `whisper_model` setting raises here, so the server never starts.

    Requirements: TR-TEC-280, TR-TEC-290, TR-TEC-370, TR-TEC-690, TR-TEC-720, TR-TEC-750,
    TR-FUN-970
    """
    settings = settings or get_settings()
    catalogue = load_catalogue(catalogue_file)
    models = ModelService(settings, catalogue)
    about = build_about(PYPROJECT_FILE, catalogue, ffmpeg(), EXAMPLE_FILE)
    jobs = JobService(
        settings, catalogue, models, runtime or real_runtime(settings), about.application.version
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        settings.models_dir.mkdir(parents=True, exist_ok=True)
        jobs.start()
        yield
        jobs.stop()

    app = FastAPI(title="Transcripteur", lifespan=lifespan)
    app.state.settings = settings
    app.state.models = models
    app.state.about = about
    app.state.sbom = cyclonedx(about)
    app.state.jobs = jobs

    # Every route names its operation explicitly, in camelCase (TR-TEC-750.4).
    @app.get("/api/health", operation_id="getHealth")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(models_api.router)
    app.include_router(about_api.router)
    app.include_router(jobs_api.router)
    app.add_middleware(jobs_api.UploadLimit, limit=lambda: settings.max_upload_bytes)

    # Mounted last: "/" must not shadow the /api routes.
    app.mount("/", UiFiles(directory=UI_DIR, html=True), name="ui")
    return app
