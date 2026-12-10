"""
version: 3
path: app/server/models/transcript.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-210, TR-TEC-560, TR-FUN-320, TR-TEC-390, TR-FUN-310, TR-FUN-560
Description: the transcript, source of truth of every export — speakers, words with their
             times, confidence, speaker, overlap zone and correction mark, and the metadata
             that make a result reproducible. Defined once here, published in the OpenAPI
             contract; validation rejects anything the editor or the exports could not trust.
"""

from typing import Any, Self

from pydantic import BaseModel, Field, field_validator, model_validator

# Speaker colours, in the order they are given (same palette as the UI, TR-FUN-320.1).
PALETTE = ("#2563eb", "#e8590c", "#16a34a", "#c026d3", "#0d9488", "#b45309", "#dc2626", "#4f46e5")
COLOUR = r"^#[0-9a-f]{6}$"
END_TOLERANCE = 0.5  # seconds a word may end after the recording (TR-TEC-210.2)


class Speaker(BaseModel):
    """A person of the recording: id `S0, S1…`, name shown, colour of the palette.

    Requirements: TR-TEC-210, TR-FUN-320
    """

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    color: str = Field(pattern=COLOUR)


class Word(BaseModel):
    """One word: text, start and end (s), probability, speaker, overlap zone, corrected.

    Requirements: TR-TEC-210
    """

    id: int = Field(ge=0)
    w: str
    s: float = Field(ge=0)
    e: float = Field(ge=0)
    p: float = Field(ge=0, le=1)
    spk: str
    ov: int | None = Field(default=None, ge=1)
    fx: int = Field(default=0, ge=0, le=1)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.s > self.e:
            raise ValueError(f"word {self.id}: start {self.s} after end {self.e}")
        return self


class Meta(BaseModel):
    """How the transcript was made: versions, models, settings, device, times.

    Requirements: TR-TEC-560
    """

    app_version: str = ""
    models: dict[str, str] = Field(default_factory=dict)  # role → "hf_id@revision"
    language: str = ""
    language_source: str = ""  # chosen, detected or setting (TR-TEC-390.4)
    device: str = ""
    compute_type: str = ""
    settings: dict[str, Any] = Field(default_factory=dict)  # never a secret
    started: str = ""
    finished: str = ""


class Transcript(BaseModel):
    """The whole transcript, compatible with the prototype's data model: words and speakers,
    no bubble (the UI groups the words, TR-FUN-310).

    Requirements: TR-TEC-210, TR-TEC-560, TR-FUN-310
    """

    file: str
    duration: float = Field(ge=0)
    device: str = ""
    revision: int = Field(default=0, ge=0)
    meta: Meta = Field(default_factory=Meta)
    speakers: list[Speaker]
    words: list[Word]

    @field_validator("speakers")
    @classmethod
    def _unique_speakers(cls, speakers: list[Speaker]) -> list[Speaker]:
        ids = [s.id for s in speakers]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate speaker id")
        return speakers

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        known = {s.id for s in self.speakers}
        seen: set[int] = set()
        previous = 0.0
        for word in self.words:
            if word.id in seen:
                raise ValueError(f"duplicate word id {word.id}")
            seen.add(word.id)
            if word.spk not in known:
                raise ValueError(f"word {word.id}: unknown speaker {word.spk}")
            if word.e > self.duration + END_TOLERANCE:
                raise ValueError(f"word {word.id}: ends after the recording")
            if word.s < previous:
                raise ValueError(f"word {word.id}: words not ordered by start")
            previous = word.s
        return self


class Saved(BaseModel):
    """Answer to a save: the new revision.

    Requirements: TR-TEC-240
    """

    revision: int


class TranscriptWithOriginal(BaseModel):
    """The JSON export with the machine transcript next to the edited one (TR-FUN-560.2).

    Requirements: TR-FUN-560, TR-FUN-760
    """

    transcript: Transcript
    original: Transcript
