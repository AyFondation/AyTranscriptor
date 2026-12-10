"""
version: 3
path: app/server/models/job.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-180, TR-TEC-220, TR-TEC-230, TR-TEC-270, TR-TEC-280, TR-FUN-140,
  TR-FUN-280, TR-FUN-960
Description: a processing job as stored in `job.json` and as the API shows it, its progress
             events, the speaker-count hint, and the settings the UI needs.
"""

from typing import Literal

from pydantic import BaseModel, Field

from app.server.models.catalogue import LanguageChoice

Status = Literal["queued", "running", "done", "failed", "cancelled"]
FINISHED: frozenset[str] = frozenset({"done", "failed", "cancelled"})
SpeakerHint = Literal["?", "2", "3", "4", "5+"]
UiLanguage = Literal["fr", "en"]  # language of the interface that sent the recording

# Machine-readable failure causes (TR-FUN-250.2/.3); the UI words them for the user.
ErrorCode = Literal[
    "undecodable",  # ffmpeg cannot read the file as audio
    "model_unavailable",  # model absent from models_dir (never downloaded while running)
    "out_of_memory",
    "interrupted",  # the server stopped twice while the job was running (TR-TEC-180.4)
    "internal",
]


class Job(BaseModel):
    """A job: what was sent, where it stands, and the choices of its first start, kept for a
    second try after a stop of the server.

    Requirements: TR-TEC-180, TR-TEC-220, TR-TEC-270, TR-FUN-280, TR-FUN-960
    """

    id: str
    file: str  # original file name, shown only, never used as a path (TR-TEC-290.1)
    status: Status = "queued"
    created: str
    duration: float | None = None
    num_speakers: SpeakerHint = "?"
    step: int = Field(default=0, ge=0, le=5)  # 1-5, TR-FUN-210.2
    percent: int = Field(default=0, ge=0, le=100)
    device: str = ""
    error: ErrorCode | None = None
    failed_step: int | None = None  # step that failed (TR-FUN-250.1)
    restarted: bool = False  # started again after a stop of the server (TR-FUN-280)
    speech_model: str | None = None  # catalogue key used since the first start (TR-FUN-280.1)
    language: LanguageChoice | None = None  # language choice of the first start (TR-FUN-280.1)
    ui_language: UiLanguage = "fr"  # names the voices (TR-TEC-220.4, TR-TEC-150.4)


class JobEvent(BaseModel):
    """One progress event (Server-Sent Events).

    Requirements: TR-TEC-180, TR-TEC-230, TR-FUN-280
    """

    status: Status
    step: int
    percent: int
    device: str
    error: ErrorCode | None = None
    failed_step: int | None = None
    restarted: bool = False


class ClientSettings(BaseModel):
    """What the UI needs to know of the settings; never a secret.

    Requirements: TR-TEC-280
    """

    low_confidence: float
    max_upload_bytes: int
