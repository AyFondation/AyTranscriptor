"""
version: 3
path: app/server/api/jobs.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-220, TR-TEC-230, TR-TEC-240, TR-TEC-250, TR-TEC-260, TR-TEC-270,
  TR-TEC-280, TR-TEC-460, TR-FUN-170, TR-FUN-960, TR-FUN-560
Description: routes of the processing jobs — upload (size limit enforced while receiving),
             list, delete, cancel, progress as Server-Sent Events, transcript read / save,
             audio with HTTP Range, exports — and the settings the UI needs.
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, MutableMapping
from pathlib import Path
from typing import Annotated, Any, cast
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from app.server.config import Settings
from app.server.models.job import FINISHED, ClientSettings, Job, SpeakerHint, UiLanguage
from app.server.models.transcript import Saved, Transcript
from app.server.services.exports import FORMATS, Format, export, file_name
from app.server.services.jobs import Conflict, InvalidCorrection, JobService, NotAudio, UnknownJob

router = APIRouter(prefix="/api", tags=["jobs"])
_CHUNK = 1024 * 1024
KEEPALIVE = 15.0  # seconds between comments on a quiet event stream

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]


class _TooLarge(Exception):
    pass


class UploadLimit:
    """Answers 413 to an upload above the limit: at once from its announced length, or as
    soon as the bytes received exceed it (TR-TEC-460.2) — never after storing it whole.

    Requirements: TR-TEC-460, TR-FUN-170
    """

    MARGIN = 64 * 1024  # multipart headers around the file

    def __init__(self, app: ASGIApp, limit: Callable[[], int]) -> None:
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not (
            scope["type"] == "http" and scope["method"] == "POST" and scope["path"] == "/api/jobs"
        ):
            await self.app(scope, receive, send)
            return
        limit = self.limit() + self.MARGIN
        headers = dict(scope["headers"])
        length = headers.get(b"content-length")
        if length is not None and length.isdigit() and int(length) > limit:
            await _refuse(send)
            return
        received = 0
        started = False

        async def counted() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                raise _TooLarge
            return message

        async def tracked(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, counted, tracked)
        except _TooLarge:
            if not started:
                await _refuse(send)


async def _refuse(send: Send) -> None:
    body = b'{"detail":"file too large"}'
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


def _service(request: Request) -> JobService:
    return cast(JobService, request.app.state.jobs)


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


Service = Annotated[JobService, Depends(_service)]
Config = Annotated[Settings, Depends(_settings)]
_UNKNOWN: dict[int | str, dict[str, Any]] = {404: {"description": "No job has this id"}}


def _unknown(job_id: str) -> HTTPException:
    return HTTPException(404, f"unknown job: {job_id}")


@router.get("/settings", operation_id="getSettings")
def get_settings(settings: Config) -> ClientSettings:
    """What the UI needs: uncertainty threshold, largest upload; never a secret.

    Requirements: TR-TEC-280, TR-FUN-170
    """
    return ClientSettings(
        low_confidence=settings.low_confidence, max_upload_bytes=settings.max_upload_bytes
    )


@router.post(
    "/jobs",
    operation_id="createJob",
    status_code=201,
    responses={
        413: {"description": "The file is larger than the limit"},
        415: {"description": "The file holds no audio that can be read"},
    },
)
async def create_job(
    service: Service,
    settings: Config,
    file: Annotated[UploadFile, File(description="The recording, audio or video")],
    num_speakers: Annotated[SpeakerHint, Form()] = "?",
    ui_language: Annotated[UiLanguage, Form()] = "fr",
) -> Job:
    """Store the recording under the job's own directory and queue its processing, with the
    language of the interface that sent it.

    Requirements: TR-TEC-220, TR-TEC-460, TR-FUN-170, TR-FUN-960
    """
    target = service.incoming()
    size = 0
    try:
        with target.open("wb") as out:
            while chunk := await file.read(_CHUNK):
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise HTTPException(413, "file too large")
                out.write(chunk)
        return await asyncio.to_thread(
            service.create, target, file.filename or "", num_speakers, ui_language
        )
    except NotAudio as e:
        raise HTTPException(415, "not an audio or video recording") from e
    finally:
        target.unlink(missing_ok=True)


@router.get("/jobs", operation_id="listJobs")
def list_jobs(service: Service) -> list[Job]:
    """Every job, most recent first.

    Requirements: TR-TEC-270
    """
    return service.list()


@router.delete("/jobs/{job_id}", operation_id="deleteJob", status_code=204, responses=_UNKNOWN)
async def delete_job(job_id: str, service: Service) -> Response:
    """Delete the job and all its files; a running job is stopped first.

    Requirements: TR-TEC-270
    """
    try:
        await asyncio.to_thread(service.delete, job_id)
    except UnknownJob as e:
        raise _unknown(job_id) from e
    return Response(status_code=204)


@router.post(
    "/jobs/{job_id}/cancel",
    operation_id="cancelJob",
    status_code=202,
    responses={**_UNKNOWN, 409: {"description": "The job is already finished"}},
)
def cancel_job(job_id: str, service: Service) -> Job:
    """Ask the job to stop.

    Requirements: TR-TEC-230, TR-TEC-180
    """
    try:
        return service.cancel(job_id)
    except UnknownJob as e:
        raise _unknown(job_id) from e
    except Conflict as e:
        raise HTTPException(409, str(e)) from e


@router.get(
    "/jobs/{job_id}/events",
    operation_id="jobEvents",
    response_class=StreamingResponse,
    responses={
        **_UNKNOWN,
        200: {
            "content": {"text/event-stream": {}},
            "description": "JobEvent objects as Server-Sent Events",
        },
    },
)
async def job_events(job_id: str, service: Service) -> StreamingResponse:
    """The job's progress: current state first, then every change, until it is finished.

    Requirements: TR-TEC-230
    """
    try:
        service.get(job_id)
    except UnknownJob as e:
        raise _unknown(job_id) from e

    async def stream() -> AsyncIterator[str]:
        seen = -1
        while True:
            version, event = await asyncio.to_thread(service.wait, job_id, seen, KEEPALIVE)
            if event is None:
                return  # deleted
            if version == seen:
                yield ": keep-alive\n\n"
                continue
            seen = version
            yield f"data: {event.model_dump_json()}\n\n"
            if event.status in FINISHED:
                return

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store"}
    )


@router.get(
    "/jobs/{job_id}/transcript",
    operation_id="getTranscript",
    responses={**_UNKNOWN, 409: {"description": "The job is not done"}},
)
def get_transcript(job_id: str, service: Service) -> Transcript:
    """The current transcript.

    Requirements: TR-TEC-240
    """
    try:
        return service.transcript(job_id)
    except UnknownJob as e:
        raise _unknown(job_id) from e
    except Conflict as e:
        raise HTTPException(409, str(e)) from e


@router.put(
    "/jobs/{job_id}/transcript",
    operation_id="saveTranscript",
    responses={
        **_UNKNOWN,
        409: {"description": "The job is not done, or the revision is not the current one"},
        422: {"description": "Invalid transcript"},
    },
)
def save_transcript(job_id: str, transcript: Transcript, service: Service) -> Saved:
    """Replace the transcript (validated, atomic); answers the new revision.

    Requirements: TR-TEC-240, TR-TEC-520
    """
    try:
        return Saved(revision=service.save(job_id, transcript))
    except UnknownJob as e:
        raise _unknown(job_id) from e
    except Conflict as e:
        raise HTTPException(409, str(e)) from e
    except InvalidCorrection as e:
        raise HTTPException(422, str(e)) from e


@router.get(
    "/jobs/{job_id}/audio",
    operation_id="getAudio",
    response_class=FileResponse,
    responses={
        **_UNKNOWN,
        200: {"content": {"audio/wav": {}}, "description": "The recording"},
        206: {"description": "The requested byte range"},
        409: {"description": "The recording is not decoded yet"},
        416: {"description": "Invalid range"},
    },
)
def get_audio(job_id: str, service: Service) -> FileResponse:
    """The recording, playable by browsers, with HTTP Range support.

    Requirements: TR-TEC-250
    """
    try:
        path: Path = service.audio(job_id)
    except UnknownJob as e:
        raise _unknown(job_id) from e
    except Conflict as e:
        raise HTTPException(409, str(e)) from e
    return FileResponse(path, media_type="audio/wav")


@router.get(
    "/jobs/{job_id}/export",
    operation_id="exportTranscript",
    response_class=Response,
    responses={
        **_UNKNOWN,
        200: {
            "content": {t.split(";")[0]: {} for t in FORMATS.values()},
            "description": "The export file",
        },
        409: {"description": "The job is not done"},
    },
)
def export_transcript(
    job_id: str,
    fmt: Format,
    service: Service,
    settings: Config,
    lang: UiLanguage = "fr",
    original: bool = False,
) -> Response:
    """The transcript in one format, built from the saved transcript only, its fixed words in
    `lang`; `original` adds the machine transcript to the JSON export.

    Requirements: TR-TEC-260, TR-FUN-770, TR-FUN-960, TR-FUN-560
    """
    try:
        transcript = service.transcript(job_id)
        machine = service.original(job_id) if original and fmt == "json" else None
    except UnknownJob as e:
        raise _unknown(job_id) from e
    except Conflict as e:
        raise HTTPException(409, str(e)) from e
    name = file_name(transcript.file, fmt)
    fallback = name.encode("ascii", "replace").decode().replace("?", "_")
    disposition = f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quote(name)}"
    return Response(
        export(transcript, fmt, settings.low_confidence, lang, machine),
        media_type=FORMATS[fmt],
        headers={"Content-Disposition": disposition},
    )
