"""
version: 5
path: app/server/services/jobs.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-180, TR-TEC-220, TR-TEC-230, TR-TEC-240, TR-TEC-270, TR-TEC-290,
  TR-TEC-520, TR-TEC-120, TR-TEC-170, TR-FUN-250, TR-FUN-560, TR-TEC-390, TR-FUN-280,
  TR-FUN-960, TR-FUN-240, TR-FUN-830, TR-FUN-260, TR-TEC-470
Description: the processing jobs — one directory per job named by its UUID, state in
             `job.json`, the machine transcript kept write-once next to the edited one; one job
             at a time in a background thread, whether a browser follows it or not, in
             submission order, cancellable; progress changes wake the event streams; a job left
             `running` by a stopped server is started again once, first in line, with the model
             and language of its first start; stopped a second time, it is marked
             `interrupted`. A stopped job keeps only its state and its upload: the files made
             while processing are deleted. Logs name jobs, steps and error codes, never words.
"""

import json
import logging
import os
import queue
import shutil
import threading
import traceback
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.server.adapters.media import DecodeError
from app.server.config import Settings
from app.server.models.catalogue import Catalogue
from app.server.models.job import FINISHED, ErrorCode, Job, JobEvent, SpeakerHint, UiLanguage
from app.server.models.speech import Cancelled, Device, OutOfMemory
from app.server.models.transcript import Transcript
from app.server.pipeline.process import Engines, Models, Request, process
from app.server.services.models import ModelService, ModelUnavailable

log = logging.getLogger(__name__)

JOBS_DIR = "jobs"
JOB_FILE = "job.json"
SOURCE = "source"  # the upload, under a fixed name (TR-TEC-460.1)
AUDIO = "audio.wav"
ORIGINAL = "transcript.original.json"
CURRENT = "transcript.json"


class UnknownJob(LookupError):
    """No job has this id.

    Requirements: TR-TEC-270
    """


class NotAudio(ValueError):
    """The upload holds no audio ffmpeg can decode (TR-FUN-120.3); no job is kept.

    Requirements: TR-TEC-220
    """


class Conflict(RuntimeError):
    """The request does not fit the job's state (not done, already finished, stale revision).

    Requirements: TR-TEC-230, TR-TEC-240
    """


class InvalidCorrection(ValueError):
    """A save clears the correction mark of a word whose text differs from the machine's.

    Requirements: TR-TEC-520
    """


@dataclass(frozen=True)
class Runtime:
    """What the jobs need from the outside world; tests give fakes.

    Requirements: TR-TEC-180
    """

    engines: Engines
    device: Callable[[], Device]
    has_audio: Callable[[Path], bool]


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _drop_work_files(directory: Path) -> None:
    for path in directory.iterdir():
        if path.name in (JOB_FILE, SOURCE):
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()


def _write(path: Path, model: BaseModel | dict[str, Any]) -> None:
    """Atomic write: a crash never leaves a truncated file (TR-TEC-240.3)."""
    data = model.model_dump_json(indent=1) if isinstance(model, BaseModel) else json.dumps(model)
    partial = path.with_name(path.name + ".partial")
    partial.write_text(data, encoding="utf-8")
    os.replace(partial, path)


class JobService:
    """Jobs on disk and the worker that processes them.

    Requirements: TR-TEC-180, TR-TEC-290
    """

    def __init__(
        self,
        settings: Settings,
        catalogue: Catalogue,
        models: ModelService,
        runtime: Runtime,
        app_version: str,
    ) -> None:
        self._settings = settings
        self._catalogue = catalogue
        self._models = models
        self._runtime = runtime
        self._app_version = app_version
        self.root = settings.data_dir / JOBS_DIR
        self._changed = threading.Condition()
        self._versions: dict[str, int] = {}
        self._cancel: set[str] = set()  # jobs the user stopped or deleted
        self._stopping = False  # the server is stopping: the running job is left `running`
        self._running: str | None = None
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._worker: threading.Thread | None = None

    # --- storage ------------------------------------------------------------------

    def _dir(self, job_id: str) -> Path:
        try:
            canonical = str(uuid.UUID(job_id))
        except ValueError as e:
            raise UnknownJob(job_id) from e
        path = self.root / canonical  # built from the UUID only (TR-TEC-290.1)
        if canonical != job_id or not (path / JOB_FILE).is_file():
            raise UnknownJob(job_id)
        return path

    def get(self, job_id: str) -> Job:
        """The job's current state.

        Requirements: TR-TEC-270
        """
        text = (self._dir(job_id) / JOB_FILE).read_text(encoding="utf-8")
        return Job.model_validate_json(text)

    def _save(self, job: Job) -> None:
        with self._changed:
            _write(self.root / job.id / JOB_FILE, job)
            self._versions[job.id] = self._versions.get(job.id, 0) + 1
            self._changed.notify_all()

    def _update(self, job_id: str, **changes: Any) -> Job:
        with self._changed:
            job = self.get(job_id).model_copy(update=changes)
            self._save(job)
            return job

    def list(self) -> list[Job]:
        """Every job, most recent first.

        Requirements: TR-TEC-270
        """
        if not self.root.is_dir():
            return []
        jobs = []
        for path in self.root.iterdir():
            try:
                jobs.append(self.get(path.name))
            except (UnknownJob, ValueError):
                continue  # an upload in progress, or not a job
        return sorted(jobs, key=lambda j: j.created, reverse=True)

    def incoming(self) -> Path:
        """A fresh file where the API streams an upload before `create`.

        Requirements: TR-TEC-220
        """
        self.root.mkdir(parents=True, exist_ok=True)
        return self.root / f".incoming-{uuid.uuid4()}"

    def create(
        self, upload: Path, file: str, hint: SpeakerHint, ui_language: UiLanguage = "fr"
    ) -> Job:
        """A job for the uploaded file, queued, with the language of the interface that sent
        it; refused when it holds no audio.

        Requirements: TR-TEC-220, TR-TEC-290, TR-FUN-120, TR-FUN-960
        """
        job = Job(
            id=str(uuid.uuid4()),
            file=file,
            created=_now(),
            num_speakers=hint,
            ui_language=ui_language,
        )
        directory = self.root / job.id
        directory.mkdir(parents=True)
        os.replace(upload, directory / SOURCE)
        if not self._runtime.has_audio(directory / SOURCE):
            shutil.rmtree(directory)
            raise NotAudio(file)
        self._save(job)
        self._queue.put(job.id)
        return job

    def delete(self, job_id: str) -> None:
        """Remove the job and every file of it; a running job is stopped first.

        Requirements: TR-TEC-270, TR-FUN-830
        """
        directory = self._dir(job_id)
        with self._changed:
            self._cancel.add(job_id)
            self._changed.wait_for(lambda: self._running != job_id, timeout=60)
            shutil.rmtree(directory)
            self._versions[job_id] = self._versions.get(job_id, 0) + 1
            self._changed.notify_all()

    def cancel(self, job_id: str) -> Job:
        """Ask the job to stop; a queued job is cancelled at once.

        Requirements: TR-TEC-180, TR-TEC-230
        """
        with self._changed:
            job = self.get(job_id)
            if job.status in FINISHED:
                raise Conflict(f"job {job.status}")
            self._cancel.add(job_id)
            if job.status == "queued":
                return self._update(job_id, status="cancelled")
            return job

    def audio(self, job_id: str) -> Path:
        """The decoded recording, playable by browsers (WAV).

        Requirements: TR-TEC-250
        """
        path = self._dir(job_id) / AUDIO
        if not path.is_file():
            raise Conflict("audio not decoded yet")
        return path

    # --- transcript ---------------------------------------------------------------

    def transcript(self, job_id: str) -> Transcript:
        """The current transcript of a finished job.

        Requirements: TR-TEC-240
        """
        directory = self._dir(job_id)
        if self.get(job_id).status != "done":
            raise Conflict("job not done")
        return Transcript.model_validate_json((directory / CURRENT).read_text(encoding="utf-8"))

    def original(self, job_id: str) -> Transcript:
        """The transcript as the pipeline produced it, never changed.

        Requirements: TR-FUN-560
        """
        text = (self._dir(job_id) / ORIGINAL).read_text(encoding="utf-8")
        return Transcript.model_validate_json(text)

    def save(self, job_id: str, transcript: Transcript) -> int:
        """Replace the current transcript; returns the new revision.

        Requirements: TR-TEC-240, TR-TEC-520
        """
        with self._changed:
            current = self.transcript(job_id)
            if transcript.revision != current.revision:
                raise Conflict(f"revision {transcript.revision} is not {current.revision}")
            machine = {w.id: w.w for w in self.original(job_id).words}
            for word in transcript.words:
                if not word.fx and word.id in machine and word.w != machine[word.id]:
                    raise InvalidCorrection(f"word {word.id} changed but not marked corrected")
            saved = transcript.model_copy(update={"revision": current.revision + 1})
            _write(self._dir(job_id) / CURRENT, saved)
            return saved.revision

    # --- events -------------------------------------------------------------------

    def wait(self, job_id: str, seen: int, timeout: float) -> tuple[int, JobEvent | None]:
        """The job's event once its state changed after version `seen` (or at once when
        `seen` is -1); `None` when the job no longer exists; same version on timeout.

        Requirements: TR-TEC-230
        """
        with self._changed:
            self._changed.wait_for(lambda: self._versions.get(job_id, 0) != seen, timeout=timeout)
            version = self._versions.get(job_id, 0)
            try:
                job = self.get(job_id)
            except UnknownJob:
                return version, None
        event = JobEvent(
            status=job.status,
            step=job.step,
            percent=job.percent,
            device=job.device,
            error=job.error,
            failed_step=job.failed_step,
            restarted=job.restarted,
        )
        return version, event

    # --- worker -------------------------------------------------------------------

    def start(self) -> None:
        """Queue again, first, a job a stop left running (marked interrupted if it was already
        a second try), queue the waiting ones, drop uploads cut by a stop, start the worker.

        Requirements: TR-TEC-180, TR-TEC-290, TR-FUN-280
        """
        self.root.mkdir(parents=True, exist_ok=True)
        self._stopping = False
        for leftover in self.root.glob(".incoming-*"):
            leftover.unlink(missing_ok=True)
        jobs = list(reversed(self.list()))  # oldest first
        for job in jobs:
            if job.status != "running":
                continue
            if job.restarted:  # stopped twice: no endless loop (TR-FUN-280.3)
                self._update(
                    job.id, status="failed", error="interrupted", failed_step=job.step or None
                )
            else:
                self._update(job.id, status="queued", restarted=True, step=0, percent=0)
                self._queue.put(job.id)
        for job in jobs:
            if job.status == "queued":
                self._queue.put(job.id)
        self._worker = threading.Thread(target=self._loop, name="jobs", daemon=True)
        self._worker.start()

    def stop(self) -> None:
        """Stop the worker: the current job stops and stays `running`, so that the next start
        processes it again (TR-FUN-280).

        Requirements: TR-TEC-180, TR-FUN-280
        """
        if self._worker is None:
            return
        with self._changed:
            self._stopping = True
        self._queue.put(None)
        self._worker.join(timeout=30)
        self._worker = None

    def _loop(self) -> None:
        while (job_id := self._queue.get()) is not None and not self._stopping:
            try:
                if self.get(job_id).status != "queued":
                    continue  # cancelled or deleted while waiting
            except UnknownJob:
                continue
            with self._changed:
                self._running = job_id
            try:
                self._run(job_id)
            finally:
                with self._changed:
                    self._running = None
                    self._cancel.discard(job_id)
                    self._changed.notify_all()

    def _run(self, job_id: str) -> None:
        job = self._update(job_id, status="running", step=1, percent=0)
        directory = self.root / job_id

        def stop() -> bool:
            return job_id in self._cancel or self._stopping

        def report(step: int, percent: int) -> None:
            current = self.get(job_id)
            self._update(job_id, step=step, percent=max(percent, current.percent))

        error: ErrorCode | None = None
        try:
            device = self._runtime.device()
            self._update(job_id, device=device.name)
            speech = self._catalogue.get(job.speech_model) if job.speech_model else None
            speech = speech or self._models.current("speech")
            language = job.language or self._models.language().language
            # recorded at the first start, used again after a stop (TR-FUN-280.1)
            self._update(job_id, speech_model=speech.key, language=language)
            diarization = self._models.current("diarization")
            service = self._models

            def alignment(language: str) -> tuple[Path, str]:
                entry = service.alignment("en" if language == "en" else "fr")
                return service.provide(entry), f"{entry.hf_id}@{entry.revision}"

            models = Models(
                speech=self._models.provide(speech),
                alignment=alignment,
                diarization=self._models.provide(diarization),
                names={e.role: f"{e.hf_id}@{e.revision}" for e in (speech, diarization)},
            )
            request = Request(
                source=directory / SOURCE,
                workdir=directory,
                file=job.file,
                hint=job.num_speakers,
                language=language,
                fallback=self._settings.language,
                device=device,
                app_version=self._app_version,
                ui_language=job.ui_language,
                settings={
                    "language": language,
                    "language_setting": self._settings.language,
                    "device": self._settings.device,
                    "speech_model": speech.key,
                    "num_speakers": job.num_speakers,
                    "low_confidence": self._settings.low_confidence,
                    "offline": self._settings.offline,
                },
            )
            transcript = process(request, self._runtime.engines, models, report, stop)
            original = directory / ORIGINAL
            if not original.exists():  # write-once (TR-TEC-290.2)
                _write(original, transcript)
            _write(directory / CURRENT, transcript)
            self._update(job_id, status="done", percent=100, duration=transcript.duration)
            return
        except Cancelled:
            if job_id in self._cancel:
                _drop_work_files(directory)  # no transcript, no intermediate (TR-FUN-240.2)
                self._update(job_id, status="cancelled")
            else:  # the server is stopping: started again at the next start (TR-FUN-280)
                log.info("job %s left running: the server stops", job_id)
            return
        except DecodeError:
            error = "undecodable"
        except ModelUnavailable:
            error = "model_unavailable"
        except OutOfMemory:
            error = "out_of_memory"
        except Exception as e:
            # where it failed, never the message: it may quote the recording (TR-TEC-470)
            where = "".join(traceback.format_tb(e.__traceback__))
            log.error("job %s failed: %s\n%s", job_id, type(e).__name__, where)
            error = "internal"
        failed = self.get(job_id)
        log.warning("job %s failed: %s at step %s", job_id, error, failed.step)
        self._update(job_id, status="failed", error=error, failed_step=failed.step or 1)
