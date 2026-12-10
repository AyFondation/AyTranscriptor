"""
version: 1
path: tests/server/unit/test_transcript_model.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-210
Description: the transcript model — field meanings, what validation rejects, the revision, and
             its publication in the OpenAPI contract.
"""

import json
from typing import Any

import pytest
from pydantic import ValidationError

from app.server.config import REPO_ROOT
from app.server.models.transcript import PALETTE, Transcript

pytestmark = pytest.mark.unit


def _transcript(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "file": "reunion.m4a",
        "duration": 10.0,
        "speakers": [
            {"id": "S0", "name": "Voix 1", "color": PALETTE[0]},
            {"id": "S1", "name": "Voix 2", "color": PALETTE[1]},
        ],
        "words": [
            {
                "id": 0,
                "w": "Bonjour",
                "s": 0.0,
                "e": 0.5,
                "p": 0.9,
                "spk": "S0",
                "ov": None,
                "fx": 0,
            },
            {"id": 1, "w": "toi", "s": 0.6, "e": 1.0, "p": 0.2, "spk": "S1", "ov": 1, "fx": 1},
        ],
    }
    data.update(changes)
    return data


@pytest.mark.req("TR-TEC-210.1", "TR-TEC-210.3")
def test_a_valid_transcript_keeps_its_fields() -> None:
    t = Transcript.model_validate(_transcript(revision=3))
    assert (t.words[1].s, t.words[1].e, t.words[1].p, t.words[1].ov, t.words[1].fx) == (
        0.6,
        1.0,
        0.2,
        1,
        1,
    )
    assert t.revision == 3 and t.meta.app_version == ""


def _word(**changes: Any) -> dict[str, Any]:
    return {"id": 0, "w": "x", "s": 0.0, "e": 0.5, "p": 0.5, "spk": "S0", **changes}


@pytest.mark.req("TR-TEC-210.1", "TR-TEC-210.2")
@pytest.mark.parametrize(
    "changes",
    [
        {"words": [_word(s=2.0, e=1.0)]},  # s > e
        {"words": [_word(e=10.6)]},  # ends after duration + 0.5
        {"words": [_word(id=0, s=1.0, e=1.2), _word(id=1, s=0.5, e=0.6)]},  # not ordered
        {"words": [_word(spk="S9")]},  # unknown speaker
        {"words": [_word(id=0), _word(id=0, s=0.6, e=0.7)]},  # duplicate word id
        {
            "speakers": [
                {"id": "S0", "name": "A", "color": "#000000"},
                {"id": "S0", "name": "B", "color": "#111111"},
            ]
        },  # duplicate speaker
        {"speakers": [{"id": "S0", "name": "A", "color": "red"}]},  # colour not #rrggbb
        {"words": [_word(p=1.5)]},  # probability outside [0, 1]
        {"words": [_word(fx=2)]},  # fx is 0 or 1
        {"revision": -1},
    ],
)
def test_validation_rejects(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Transcript.model_validate(_transcript(**changes))


@pytest.mark.req("TR-TEC-210.2")
def test_a_word_may_end_half_a_second_after_the_recording() -> None:
    Transcript.model_validate(_transcript(words=[_word(e=10.5)]))


@pytest.mark.req("TR-TEC-210.4")
@pytest.mark.static  # reads the generated contract
def test_the_model_is_published_in_the_openapi_contract() -> None:
    schemas = json.loads((REPO_ROOT / "contracts" / "openapi.json").read_text("utf-8"))
    components = schemas["components"]["schemas"]
    assert {"file", "duration", "device", "revision", "meta", "speakers", "words"} <= set(
        components["Transcript"]["properties"]
    )
    assert {"id", "w", "s", "e", "p", "spk", "ov", "fx"} == set(components["Word"]["properties"])
