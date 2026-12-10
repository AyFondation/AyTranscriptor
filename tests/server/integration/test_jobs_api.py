"""
version: 7
path: tests/server/integration/test_jobs_api.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-100, TR-TEC-120, TR-TEC-170, TR-TEC-180, TR-TEC-220, TR-TEC-230,
  TR-TEC-240, TR-TEC-250, TR-TEC-260, TR-TEC-270, TR-TEC-280, TR-TEC-290, TR-TEC-410,
  TR-TEC-460, TR-TEC-520, TR-TEC-560, TR-FUN-120, TR-FUN-170, TR-FUN-210, TR-FUN-250,
  TR-FUN-560, TR-FUN-770, TR-FUN-830, TR-TEC-390, TR-FUN-180, TR-FUN-280, TR-FUN-960,
  TR-FUN-240, TR-FUN-260, TR-FUN-270, TR-FUN-310, TR-FUN-320, TR-TEC-470, TR-FUN-760
Description: the processing jobs through the HTTP API, the application started (worker
             running), real ffmpeg decoding of a generated recording and fake speech engines —
             upload, events, cancellation, transcript, audio, exports, list, delete, errors,
             restart (a job cut by a stop starts again once). Every documented response of
             each route.
"""

import dataclasses
import json
import logging
import threading
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.datastructures import UploadFile

from app.server.adapters.media import DecodeError
from app.server.api import jobs as jobs_api
from app.server.config import Settings
from app.server.main import create_app
from app.server.models.speech import OutOfMemory
from app.server.models.transcript import Transcript
from app.server.services.jobs import JOB_FILE, ORIGINAL
from app.server.services.models import snapshot_dir
from tests.helpers import make_settings
from tests.server.fakes import CATALOGUE, SEGMENTS, FakeEngines, models_present, tone

pytestmark = pytest.mark.integration


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    s = make_settings(tmp_path)
    models_present(s.models_dir)
    return s


@pytest.fixture
def engines() -> FakeEngines:
    return FakeEngines()


@pytest.fixture
def client(settings: Settings, engines: FakeEngines) -> Iterator[TestClient]:
    with TestClient(create_app(settings, runtime=engines.runtime())) as c:
        yield c


def _upload(
    client: TestClient, path: Path, name: str = "réunion.m4a", hint: str = "?", **form: str
) -> Any:
    with path.open("rb") as f:
        return client.post(
            "/api/jobs",
            files={"file": (name, f, "audio/mp4")},
            data={"num_speakers": hint, **form},
        )


def _events(client: TestClient, job_id: str) -> list[dict[str, Any]]:
    with client.stream("GET", f"/api/jobs/{job_id}/events") as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        return [json.loads(line[6:]) for line in response.iter_lines() if line.startswith("data: ")]


def _done(client: TestClient, tmp_path: Path, **kwargs: Any) -> str:
    job = _upload(client, tone(tmp_path / "in.wav"), **kwargs).json()
    assert _events(client, job["id"])[-1]["status"] == "done"
    return str(job["id"])


@pytest.mark.req("TR-TEC-100.1", "TR-TEC-220.1", "TR-TEC-290.2", "TR-FUN-560.1")
def test_a_recording_goes_through_every_stage(
    client: TestClient, settings: Settings, tmp_path: Path
) -> None:
    response = _upload(client, tone(tmp_path / "in.wav"))
    assert response.status_code == 201
    job = response.json()
    assert job["status"] == "queued" and job["file"] == "réunion.m4a" and job["created"]
    assert uuid.UUID(job["id"]).version == 4
    assert _events(client, job["id"])[-1] == {
        "status": "done",
        "step": 5,
        "percent": 100,
        "device": "cpu",
        "error": None,
        "failed_step": None,
        "restarted": False,
    }
    transcript = Transcript.model_validate(client.get(f"/api/jobs/{job['id']}/transcript").json())
    assert [w.w for w in transcript.words] == ["Bonjour", "à", "tous.", "Salut", "et", "moi"]
    assert [w.spk for w in transcript.words] == ["S0"] * 3 + ["S1"] * 3
    assert [w.ov for w in transcript.words] == [None] * 4 + [1, 1]
    assert transcript.duration == pytest.approx(3.0, abs=0.05)
    directory = settings.data_dir / "jobs" / job["id"]
    assert sorted(p.name for p in directory.iterdir()) == [
        "audio.wav",
        "job.json",
        "source",
        "transcript.json",
        "transcript.original.json",
    ]


@pytest.mark.req(
    "TR-TEC-180.1",
    "TR-TEC-180.2",
    "TR-TEC-230.1",
    "TR-TEC-230.2",
    "TR-FUN-210.2",
    "TR-FUN-210.3",
    "TR-TEC-170.4",
)
def test_progress_events_never_go_back_and_end_with_the_job(
    client: TestClient, engines: FakeEngines, tmp_path: Path
) -> None:
    engines.hold = threading.Event()
    job = _upload(client, tone(tmp_path / "in.wav")).json()
    seen: list[dict[str, Any]] = []

    def listen() -> None:
        seen.extend(_events(client, job["id"]))

    listener = threading.Thread(target=listen)
    listener.start()
    time.sleep(0.3)
    engines.hold.set()
    listener.join(timeout=30)
    assert seen[0]["status"] in {"queued", "running"}
    assert [e["percent"] for e in seen] == sorted(e["percent"] for e in seen)
    assert [e["step"] for e in seen] == sorted(e["step"] for e in seen)
    # the stream sends the latest state: fast stages may be coalesced, never reordered
    assert 2 in {e["step"] for e in seen} and {e["step"] for e in seen} <= {1, 2, 3, 4, 5}
    assert seen[-1]["step"] == 5 and seen[-1]["status"] == "done"
    assert all(e["percent"] < 100 for e in seen[:-1]) and seen[-1]["percent"] == 100
    assert {e["device"] for e in seen if e["status"] == "running"} == {"cpu"}


@pytest.mark.req("TR-TEC-180.3", "TR-TEC-230.3")
def test_a_running_job_is_cancelled_within_five_seconds(
    client: TestClient, engines: FakeEngines, tmp_path: Path
) -> None:
    engines.hold = threading.Event()  # never set: recognition runs until cancelled
    job = _upload(client, tone(tmp_path / "in.wav")).json()
    deadline = time.monotonic() + 5
    while client.get("/api/jobs").json()[0]["status"] != "running":
        assert time.monotonic() < deadline
        time.sleep(0.02)
    started = time.monotonic()
    assert client.post(f"/api/jobs/{job['id']}/cancel").status_code == 202
    assert _events(client, job["id"])[-1]["status"] == "cancelled"
    assert time.monotonic() - started < 5
    assert client.post(f"/api/jobs/{job['id']}/cancel").status_code == 409
    assert client.post(f"/api/jobs/{uuid.uuid4()}/cancel").status_code == 404


@pytest.mark.req("TR-TEC-180.1", "TR-TEC-230.3")
def test_jobs_run_one_at_a_time_and_a_queued_one_is_cancelled_at_once(
    client: TestClient, engines: FakeEngines, tmp_path: Path
) -> None:
    engines.hold = threading.Event()
    first = _upload(client, tone(tmp_path / "a.wav")).json()
    second = _upload(client, tone(tmp_path / "b.wav")).json()
    time.sleep(0.3)
    statuses = {j["id"]: j["status"] for j in client.get("/api/jobs").json()}
    assert (statuses[first["id"]], statuses[second["id"]]) == ("running", "queued")
    assert client.post(f"/api/jobs/{second['id']}/cancel").json()["status"] == "cancelled"
    engines.hold.set()
    assert _events(client, first["id"])[-1]["status"] == "done"


@pytest.mark.req("TR-TEC-220.2", "TR-FUN-120.3", "TR-TEC-460.1")
def test_uploads_that_are_refused(client: TestClient, settings: Settings, tmp_path: Path) -> None:
    text = tmp_path / "notes.txt"
    text.write_text("pas un enregistrement", encoding="utf-8")
    assert _upload(client, text, name="notes.txt").status_code == 415
    assert _upload(client, tone(tmp_path / "in.wav"), hint="7").status_code == 422
    assert client.get("/api/jobs").json() == []  # no job left behind
    assert [p.name for p in (settings.data_dir / "jobs").iterdir()] == []


@pytest.mark.req("TR-TEC-460.1", "TR-TEC-290.1")
def test_the_file_name_is_never_a_path(
    client: TestClient, settings: Settings, tmp_path: Path
) -> None:
    job = _upload(client, tone(tmp_path / "in.wav"), name="../../etc/x\x07.wav").json()
    assert job["file"].startswith("../../etc/x")  # shown, never used as a path
    assert (settings.data_dir / "jobs" / job["id"] / "source").is_file()
    assert not (settings.data_dir.parent / "etc").exists()


@pytest.mark.req("TR-TEC-220.2", "TR-FUN-170.3", "TR-TEC-460.2", "TR-TEC-280.2")
def test_a_file_above_the_limit_is_refused_while_it_arrives(
    tmp_path: Path, engines: FakeEngines
) -> None:
    settings = make_settings(tmp_path, max_upload_bytes=50_000)
    with TestClient(create_app(settings, runtime=engines.runtime())) as client:
        assert _upload(client, tone(tmp_path / "big.wav", seconds=2)).status_code == 413
        small = tone(tmp_path / "small.wav", seconds=0.2)
        assert _upload(client, small).status_code == 201
        assert client.get("/api/settings").json() == {
            "low_confidence": 0.6,
            "max_upload_bytes": 50_000,
        }


@pytest.mark.req("TR-TEC-240.1", "TR-TEC-240.2", "TR-TEC-210.3")
def test_transcript_read_and_save(client: TestClient, engines: FakeEngines, tmp_path: Path) -> None:
    job_id = _done(client, tmp_path)
    url = f"/api/jobs/{job_id}/transcript"
    transcript = client.get(url).json()
    valid = json.loads(json.dumps(transcript))  # a deep copy, kept valid
    transcript["speakers"][0]["name"] = "Léa"
    saved = client.put(url, json=transcript)
    assert saved.status_code == 200 and saved.json() == {"revision": 1}
    assert client.get(url).json()["speakers"][0]["name"] == "Léa"
    assert client.put(url, json=transcript).status_code == 409  # revision 0 is stale
    transcript["revision"] = 1
    transcript["words"][0]["e"] = 99.0
    assert client.put(url, json=transcript).status_code == 422
    assert client.get(f"/api/jobs/{uuid.uuid4()}/transcript").status_code == 404
    assert (
        client.put(f"/api/jobs/{uuid.uuid4()}/transcript", json=client.get(url).json()).status_code
        == 404
    )
    engines.hold = threading.Event()
    running = _upload(client, tone(tmp_path / "b.wav")).json()["id"]
    assert client.get(f"/api/jobs/{running}/transcript").status_code == 409
    assert client.put(f"/api/jobs/{running}/transcript", json=valid).status_code == 409
    engines.hold.set()


@pytest.mark.req("TR-TEC-520.1")
def test_a_changed_word_must_stay_marked_corrected(client: TestClient, tmp_path: Path) -> None:
    job_id = _done(client, tmp_path)
    url = f"/api/jobs/{job_id}/transcript"
    transcript = client.get(url).json()
    transcript["words"][0].update(w="Bonsoir", fx=0)
    assert client.put(url, json=transcript).status_code == 422
    transcript["words"][0]["fx"] = 1
    assert client.put(url, json=transcript).status_code == 200


@pytest.mark.req("TR-TEC-240.3", "TR-TEC-290.2", "TR-FUN-560.1")
def test_saves_are_atomic_and_the_original_never_changes(
    client: TestClient, settings: Settings, tmp_path: Path
) -> None:
    job_id = _done(client, tmp_path)
    directory = settings.data_dir / "jobs" / job_id
    original = (directory / ORIGINAL).read_bytes()
    transcript = client.get(f"/api/jobs/{job_id}/transcript").json()
    transcript["words"][0].update(w="Bonsoir", fx=1)
    client.put(f"/api/jobs/{job_id}/transcript", json=transcript)
    assert (directory / ORIGINAL).read_bytes() == original
    assert not list(directory.glob("*.partial"))


@pytest.mark.req("TR-TEC-250.1", "TR-TEC-250.2")
def test_audio_with_ranges(client: TestClient, tmp_path: Path) -> None:
    job_id = _done(client, tmp_path)
    url = f"/api/jobs/{job_id}/audio"
    whole = client.get(url)
    assert whole.status_code == 200 and whole.headers["content-type"] == "audio/wav"
    assert whole.content[:4] == b"RIFF"
    part = client.get(url, headers={"Range": "bytes=10-19"})
    assert part.status_code == 206 and part.content == whole.content[10:20]
    assert part.headers["content-range"] == f"bytes 10-19/{len(whole.content)}"
    assert client.get(url, headers={"Range": "bytes=999999999-"}).status_code == 416
    assert client.get(f"/api/jobs/{uuid.uuid4()}/audio").status_code == 404


@pytest.mark.req("TR-TEC-260.1", "TR-TEC-260.2", "TR-TEC-260.3", "TR-FUN-770.1")
def test_exports(client: TestClient, engines: FakeEngines, tmp_path: Path) -> None:
    job_id = _done(client, tmp_path)
    transcript = client.get(f"/api/jobs/{job_id}/transcript").json()
    transcript["speakers"][0]["name"] = "Léa"
    client.put(f"/api/jobs/{job_id}/transcript", json=transcript)
    text = client.get(f"/api/jobs/{job_id}/export", params={"fmt": "txt"})
    assert text.status_code == 200 and text.headers["content-type"].startswith("text/plain")
    assert text.text.startswith("[0:00] Léa : Bonjour à tous.")  # the saved state
    assert "filename*=UTF-8''r%C3%A9union-transcription.txt" in text.headers["content-disposition"]
    for fmt, kind in [
        ("docx", "officedocument"),
        ("srt", "subrip"),
        ("vtt", "text/vtt"),
        ("json", "application/json"),
    ]:
        response = client.get(f"/api/jobs/{job_id}/export", params={"fmt": fmt})
        assert response.status_code == 200 and kind in response.headers["content-type"]
        disposition = response.headers["content-disposition"]
        assert f"filename*=UTF-8''r%C3%A9union-transcription.{fmt}" in disposition
    assert client.get(f"/api/jobs/{job_id}/export", params={"fmt": "pdf"}).status_code == 422
    assert client.get(f"/api/jobs/{uuid.uuid4()}/export", params={"fmt": "txt"}).status_code == 404
    engines.hold = threading.Event()
    running = _upload(client, tone(tmp_path / "b.wav")).json()["id"]
    assert client.get(f"/api/jobs/{running}/export", params={"fmt": "txt"}).status_code == 409
    engines.hold.set()


@pytest.mark.req("TR-TEC-270.1", "TR-TEC-270.2", "TR-FUN-830.2")
def test_list_and_delete(
    client: TestClient, settings: Settings, engines: FakeEngines, tmp_path: Path
) -> None:
    first = _done(client, tmp_path)
    engines.hold = threading.Event()
    second = _upload(client, tone(tmp_path / "b.wav")).json()["id"]
    listed = client.get("/api/jobs").json()
    assert [j["id"] for j in listed] == [second, first]
    assert {"id", "file", "status", "created", "duration"} <= set(listed[0])
    assert listed[1]["duration"] == pytest.approx(3.0, abs=0.05)
    time.sleep(0.3)
    assert client.delete(f"/api/jobs/{second}").status_code == 204  # running: stopped first
    assert client.delete(f"/api/jobs/{first}").status_code == 204
    assert client.get("/api/jobs").json() == []
    assert list((settings.data_dir / "jobs").iterdir()) == []
    assert client.delete(f"/api/jobs/{first}").status_code == 404
    assert client.get(f"/api/jobs/{first}/events").status_code == 404


@pytest.mark.req("TR-FUN-250.2", "TR-FUN-250.3", "TR-TEC-410.2")
@pytest.mark.parametrize(
    ("failure", "code"),
    [
        (OutOfMemory("CUDA out of memory"), "out_of_memory"),
        (RuntimeError("boom"), "internal"),
        ("missing model", "model_unavailable"),
        ("undecodable", "undecodable"),
    ],
)
def test_failures_give_a_machine_readable_code_and_the_step(
    settings: Settings, engines: FakeEngines, tmp_path: Path, failure: object, code: str
) -> None:
    runtime = engines.runtime()
    if failure == "missing model":
        entry = CATALOGUE.default("diarization")
        snapshot_dir(settings.models_dir, entry).rmdir()  # never downloaded while running
    elif failure == "undecodable":

        def broken(source: Path, target: Path) -> float:
            raise DecodeError("broken")

        runtime = engines.runtime(broken)
    else:
        assert isinstance(failure, BaseException)
        engines.fail = failure
    with TestClient(create_app(settings, runtime=runtime)) as client:
        job = _upload(client, tone(tmp_path / "in.wav")).json()
        last = _events(client, job["id"])[-1]
    assert (last["status"], last["error"]) == ("failed", code)
    assert last["failed_step"] == {"out_of_memory": 2, "internal": 2}.get(code, 1)


@pytest.mark.req("TR-TEC-120.1", "TR-TEC-140.1", "TR-TEC-560.1")
def test_the_chosen_model_hint_and_settings_are_used_and_recorded(
    client: TestClient, settings: Settings, engines: FakeEngines, tmp_path: Path
) -> None:
    assert client.put("/api/models/current", json={"key": "medium"}).status_code == 200
    job_id = _done(client, tmp_path, hint="5+")
    medium = CATALOGUE.get("medium")
    assert medium is not None
    assert engines.recognized is not None and engines.diarized is not None
    assert engines.recognized[:2] == (snapshot_dir(settings.models_dir, medium), "fr")
    assert engines.diarized[0].minimum == 5
    meta = client.get(f"/api/jobs/{job_id}/transcript").json()["meta"]
    assert meta["models"]["speech"] == f"{medium.hf_id}@{medium.revision}"
    assert (meta["device"], meta["compute_type"], meta["language"]) == ("cpu", "int8", "fr")
    assert meta["settings"]["speech_model"] == "medium" and meta["app_version"]
    assert meta["started"] <= meta["finished"]
    assert "hf_token" not in json.dumps(meta)


def _wait_status(client: TestClient, job_id: str, status: str) -> dict[str, Any]:
    deadline = time.monotonic() + 5
    while True:
        job: dict[str, Any] = next(j for j in client.get("/api/jobs").json() if j["id"] == job_id)
        if job["status"] == status:
            return job
        assert time.monotonic() < deadline, job
        time.sleep(0.02)


def _app(settings: Settings, engines: FakeEngines) -> TestClient:
    return TestClient(create_app(settings, runtime=engines.runtime()))


@pytest.mark.req("TR-TEC-180.4", "TR-TEC-290.3", "TR-FUN-280.1", "TR-FUN-280.2", "TR-FUN-280.4")
def test_a_job_stopped_with_the_server_starts_again_first_with_its_first_choices(
    settings: Settings, engines: FakeEngines, tmp_path: Path
) -> None:
    engines.hold = threading.Event()  # recognition waits: the server stops in the middle
    with _app(settings, engines) as client:
        engines.hold.set()
        kept = _done(client, tmp_path)
        engines.hold.clear()
        client.put("/api/models/current", json={"key": "medium"})
        client.put("/api/models/language", json={"language": "en"})
        cut = _upload(client, tone(tmp_path / "a.wav"), hint="3").json()["id"]
        _wait_status(client, cut, "running")
        waiting = _upload(client, tone(tmp_path / "b.wav")).json()["id"]
        stopped = _upload(client, tone(tmp_path / "c.wav")).json()["id"]
        client.post(f"/api/jobs/{stopped}/cancel")
        client.put("/api/models/current", json={"key": "large-v3"})  # changed after its start
        client.put("/api/models/language", json={"language": "auto"})
    # a clean stop leaves the job running, not stopped by the user
    assert json.loads((settings.data_dir / "jobs" / cut / JOB_FILE).read_text())["status"] == (
        "running"
    )

    with _app(settings, engines) as client:
        again = _wait_status(client, cut, "running")  # first in line, before `waiting`
        assert again["restarted"] is True and again["num_speakers"] == "3"
        assert _wait_status(client, waiting, "queued")["restarted"] is False
        assert _wait_status(client, stopped, "cancelled")["restarted"] is False
        engines.hold.set()
        events = _events(client, cut)
        assert events[-1]["status"] == "done" and all(e["restarted"] for e in events)
        assert _events(client, waiting)[-1]["status"] == "done"
        meta = _meta(client, cut)
        medium = CATALOGUE.get("medium")
        assert medium is not None
        assert meta["models"]["speech"] == f"{medium.hf_id}@{medium.revision}"
        assert (meta["language"], meta["language_source"]) == ("en", "chosen")
        assert _meta(client, waiting)["settings"]["speech_model"] == "large-v3"
        assert client.get(f"/api/jobs/{kept}/transcript").status_code == 200


@pytest.mark.req("TR-TEC-180.4", "TR-FUN-280.3")
def test_a_job_stopped_twice_with_the_server_is_marked_interrupted(
    settings: Settings, engines: FakeEngines, tmp_path: Path
) -> None:
    engines.hold = threading.Event()
    with _app(settings, engines) as client:
        cut = _upload(client, tone(tmp_path / "a.wav")).json()["id"]
        _wait_status(client, cut, "running")
    with _app(settings, engines) as client:
        assert _wait_status(client, cut, "running")["restarted"] is True
        waiting = _upload(client, tone(tmp_path / "b.wav")).json()["id"]
    with _app(settings, engines) as client:
        failed = _wait_status(client, cut, "failed")
        assert (failed["error"], failed["failed_step"]) == ("interrupted", 2)
        engines.hold.set()
        assert _events(client, waiting)[-1]["status"] == "done"


def _meta(client: TestClient, job_id: str) -> dict[str, Any]:
    return dict(client.get(f"/api/jobs/{job_id}/transcript").json()["meta"])


@pytest.mark.req("TR-TEC-390.3", "TR-TEC-390.4", "TR-FUN-180.3")
@pytest.mark.parametrize(("found", "alignment"), [("fr", "french"), ("en", "960h")])
def test_the_detected_language_is_used_and_recorded(
    client: TestClient, engines: FakeEngines, tmp_path: Path, found: str, alignment: str
) -> None:
    engines.detected = found
    meta = _meta(client, _done(client, tmp_path))
    assert (meta["language"], meta["language_source"]) == (found, "detected")
    assert engines.recognized is not None and engines.recognized[1] == found
    assert alignment in meta["models"]["alignment"]


@pytest.mark.req("TR-TEC-390.2")
def test_without_speech_the_language_setting_is_used(
    client: TestClient, engines: FakeEngines, tmp_path: Path
) -> None:
    engines.detected = None
    meta = _meta(client, _done(client, tmp_path))
    assert (meta["language"], meta["language_source"]) == ("fr", "setting")


@pytest.mark.req("TR-FUN-180.4", "TR-TEC-390.5")
def test_a_language_forced_in_the_settings_is_used_without_detection(
    client: TestClient, engines: FakeEngines, tmp_path: Path
) -> None:
    client.put("/api/models/language", json={"language": "en"})
    meta = _meta(client, _done(client, tmp_path))
    assert (meta["language"], meta["language_source"]) == ("en", "chosen")
    assert engines.detections == 0


@pytest.mark.req("TR-TEC-220.4", "TR-TEC-150.4", "TR-FUN-960.4")
def test_the_interface_language_names_the_voices(client: TestClient, tmp_path: Path) -> None:
    english = _done(client, tmp_path, ui_language="en")
    french = _done(client, tmp_path)  # default
    names = {
        job: [s["name"] for s in client.get(f"/api/jobs/{job}/transcript").json()["speakers"]]
        for job in (english, french)
    }
    assert names[english][0] == "Voice 1" and names[french][0] == "Voix 1"
    kept = {j["id"]: j["ui_language"] for j in client.get("/api/jobs").json()}
    assert (kept[english], kept[french]) == ("en", "fr")
    refused = _upload(client, tone(tmp_path / "x.wav"), ui_language="de")
    assert refused.status_code == 422


@pytest.mark.req("TR-TEC-260.4")
def test_exports_take_the_language_of_their_fixed_words(
    client: TestClient, engines: FakeEngines, tmp_path: Path
) -> None:
    job = _done(client, tmp_path)
    english = client.get(f"/api/jobs/{job}/export", params={"fmt": "txt", "lang": "en"})
    french = client.get(f"/api/jobs/{job}/export", params={"fmt": "txt"})
    assert english.status_code == 200 and french.status_code == 200
    assert ": " in english.text and " : " not in english.text
    assert " : " in french.text
    refused = client.get(f"/api/jobs/{job}/export", params={"fmt": "txt", "lang": "de"})
    assert refused.status_code == 422


@pytest.mark.req("TR-TEC-220.3")
def test_an_upload_is_written_to_disk_piece_by_piece(
    client: TestClient, settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[int] = []
    read = UploadFile.read

    async def recorded(self: UploadFile, size: int = -1) -> bytes:
        asked.append(size)
        return await read(self, size)

    monkeypatch.setattr(UploadFile, "read", recorded)
    small, large = tone(tmp_path / "small.wav", seconds=1), tone(tmp_path / "large.wav", seconds=20)
    sizes = {}
    for path in (small, large):
        asked.clear()
        job = _upload(client, path).json()
        stored = settings.data_dir / "jobs" / job["id"] / "source"
        assert stored.stat().st_size == path.stat().st_size  # every byte on disk
        sizes[path.name] = list(asked)
    # the same bounded piece whatever the size: memory does not grow with the file
    assert set(sizes["small.wav"]) == set(sizes["large.wav"]) == {jobs_api._CHUNK}
    assert len(sizes["large.wav"]) > large.stat().st_size // jobs_api._CHUNK


@pytest.mark.req("TR-FUN-240.2")
def test_a_stopped_job_keeps_no_work_file_and_no_transcript(
    client: TestClient, settings: Settings, engines: FakeEngines, tmp_path: Path
) -> None:
    engines.hold = threading.Event()  # never set: stopped while it recognises
    job = _upload(client, tone(tmp_path / "in.wav")).json()
    _wait_status(client, job["id"], "running")
    client.post(f"/api/jobs/{job['id']}/cancel")
    assert _events(client, job["id"])[-1]["status"] == "cancelled"
    directory = settings.data_dir / "jobs" / job["id"]
    assert sorted(p.name for p in directory.iterdir()) == ["job.json", "source"]
    assert client.get(f"/api/jobs/{job['id']}/transcript").status_code == 409


@pytest.mark.req("TR-FUN-260.1")
def test_a_job_runs_to_its_end_with_nobody_watching(client: TestClient, tmp_path: Path) -> None:
    job = _upload(client, tone(tmp_path / "in.wav")).json()  # no event stream opened
    _wait_status(client, job["id"], "done")
    assert client.get(f"/api/jobs/{job['id']}/transcript").status_code == 200


@pytest.mark.req("TR-FUN-270.2", "TR-FUN-270.5")
def test_a_new_model_choice_applies_to_the_next_recording_only(
    client: TestClient, engines: FakeEngines, tmp_path: Path
) -> None:
    engines.hold = threading.Event()
    first = _upload(client, tone(tmp_path / "a.wav")).json()["id"]
    _wait_status(client, first, "running")
    assert client.put("/api/models/current", json={"key": "medium"}).status_code == 200
    second = _upload(client, tone(tmp_path / "b.wav")).json()["id"]
    engines.hold.set()
    _wait_status(client, second, "done")
    default, medium = CATALOGUE.default("speech"), CATALOGUE.get("medium")
    assert medium is not None and default.key != "medium"
    assert _meta(client, first)["models"]["speech"] == f"{default.hf_id}@{default.revision}"
    assert _meta(client, second)["models"]["speech"] == f"{medium.hf_id}@{medium.revision}"


@pytest.mark.req("TR-FUN-310.3", "TR-FUN-320.2")
def test_the_server_stores_words_and_speaker_colours_but_no_bubble(
    client: TestClient, tmp_path: Path
) -> None:
    job_id = _done(client, tmp_path)
    url = f"/api/jobs/{job_id}/transcript"
    saved = client.get(url).json()
    assert set(saved) == set(Transcript.model_fields)
    assert "bubble" not in json.dumps(saved).lower()
    first = saved["speakers"][0]["color"]
    # a third person added, the second one merged into the first: colours kept as stored
    saved["speakers"].append({"id": "S2", "name": "Léa", "color": "#c026d3"})
    saved["speakers"] = [s for s in saved["speakers"] if s["id"] != "S1"]
    saved["words"] = [{**w, "spk": "S0"} if w["spk"] == "S1" else w for w in saved["words"]]
    saved["words"] = [{**w, "ov": None} for w in saved["words"]]
    assert client.put(url, json=saved).status_code == 200
    kept = {s["id"]: s["color"] for s in client.get(url).json()["speakers"]}
    assert kept == {"S0": first, "S2": "#c026d3"}


@pytest.mark.req("TR-FUN-830.3")
def test_deleting_a_running_job_stops_it_first(
    client: TestClient, settings: Settings, engines: FakeEngines, tmp_path: Path
) -> None:
    engines.hold = threading.Event()  # never set: only a stop ends the recognition
    running = _upload(client, tone(tmp_path / "a.wav")).json()["id"]
    _wait_status(client, running, "running")
    started = time.monotonic()
    assert client.delete(f"/api/jobs/{running}").status_code == 204
    assert time.monotonic() - started < 5
    assert not (settings.data_dir / "jobs" / running).exists()
    engines.hold = None
    _done(client, tmp_path)  # the worker is free for the next recording


MARKER = "Zyxtrapodoque"


@pytest.mark.req("TR-TEC-470.1")
@pytest.mark.parametrize("failure", [None, RuntimeError(f"boom near {MARKER}")])
def test_logs_never_contain_the_words_of_a_recording(
    settings: Settings, caplog: pytest.LogCaptureFixture, tmp_path: Path, failure: object
) -> None:
    said = dataclasses.replace(SEGMENTS[0].words[0], w=f" {MARKER}")
    first = dataclasses.replace(
        SEGMENTS[0], text=f" {MARKER} à tous.", words=(said, *SEGMENTS[0].words[1:])
    )
    engines = FakeEngines(segments=(first, SEGMENTS[1]))
    caplog.set_level(logging.DEBUG)
    with TestClient(create_app(settings, runtime=engines.runtime())) as client:
        job_id = _done(client, tmp_path)
        url = f"/api/jobs/{job_id}/transcript"
        transcript = client.get(url).json()
        assert transcript["words"][0]["w"] == MARKER
        transcript["words"][1]["w"] = f"{MARKER}s"
        transcript["words"][1]["fx"] = 1
        assert client.put(url, json=transcript).status_code == 200
        for fmt in ("txt", "srt", "vtt", "json", "docx"):
            assert client.get(f"/api/jobs/{job_id}/export", params={"fmt": fmt}).status_code == 200
        if isinstance(failure, BaseException):
            engines.fail = failure  # an error message quoting the words is not logged either
            failed = _upload(client, tone(tmp_path / "b.wav")).json()["id"]
            assert _events(client, failed)[-1]["status"] == "failed"
    assert caplog.records  # the run did log something
    assert MARKER.lower() not in caplog.text.lower()


@pytest.mark.req("TR-FUN-560.2", "TR-FUN-760.2")
def test_the_json_export_can_carry_the_original_transcript(
    client: TestClient, tmp_path: Path
) -> None:
    job_id = _done(client, tmp_path)
    url = f"/api/jobs/{job_id}/transcript"
    edited = client.get(url).json()
    edited["speakers"][0]["name"] = "Léa"
    assert client.put(url, json=edited).status_code == 200
    export = f"/api/jobs/{job_id}/export"
    plain = client.get(export, params={"fmt": "json"}).json()
    assert Transcript.model_validate(plain).speakers[0].name == "Léa"  # unchanged by default
    both = client.get(export, params={"fmt": "json", "original": "true"}).json()
    assert set(both) == {"transcript", "original"}
    assert both["transcript"] == plain
    assert both["original"]["speakers"][0]["name"] == "Voix 1"
    assert both["original"]["revision"] == 0
    text = client.get(export, params={"fmt": "txt", "original": "true"}).text
    assert text == client.get(export, params={"fmt": "txt"}).text  # JSON only
