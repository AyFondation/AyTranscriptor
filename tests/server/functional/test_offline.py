"""
version: 2
path: tests/server/functional/test_offline.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-400, TR-FUN-180
Description: real-model tests (on demand: `pytest --models`, models/ and test-recordings/
             filled), in offline mode, every outbound connection refused by the test — a full
             job on a reference recording completes and nothing tried to reach the network; the
             French and the English reference recordings are transcribed in their own language
             with realigned words.
"""

import json
import socket
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.server.config import REPO_ROOT
from app.server.main import create_app
from app.server.services.models import snapshot_dir
from tests.helpers import make_settings
from tests.recordings import Recording
from tests.server.fakes import CATALOGUE

pytestmark = [pytest.mark.functional, pytest.mark.models]

MODELS = REPO_ROOT / "models"
LOCAL = ("127.0.0.1", "::1", "localhost")


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[object]]:
    """Every connection or name lookup outside this machine is refused and recorded."""
    tried: list[object] = []
    connect, lookup = socket.socket.connect, socket.getaddrinfo

    def guarded_connect(self: socket.socket, address: Any) -> None:
        if self.family in (socket.AF_INET, socket.AF_INET6) and address[0] not in LOCAL:
            tried.append(address)
            raise OSError("network blocked by the test")
        connect(self, address)

    def guarded_lookup(host: Any, *args: Any, **kwargs: Any) -> Any:
        if host not in LOCAL and host is not None:
            tried.append(host)
            raise socket.gaierror("network blocked by the test")
        return lookup(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket, "getaddrinfo", guarded_lookup)
    yield tried


def _transcribe(tmp_path: Path, recording: Recording) -> dict[str, Any]:
    """The recording through the application with the real models; its transcript."""
    needed = [CATALOGUE.default("speech"), CATALOGUE.default("diarization")]
    needed += [CATALOGUE.default("alignment", lang) for lang in ("fr", "en")]
    if not all(snapshot_dir(MODELS, entry).is_dir() for entry in needed):
        pytest.skip("models/ is not filled: run `make models`")
    settings = make_settings(tmp_path, models_dir=MODELS, offline=True)
    with TestClient(create_app(settings)) as client:
        with recording.wav().open("rb") as f:
            files = {"file": (recording.wav().name, f, "audio/wav")}
            job = client.post("/api/jobs", files=files, data={"num_speakers": "?"}).json()
        with client.stream("GET", f"/api/jobs/{job['id']}/events") as events:
            states = [json.loads(line[6:]) for line in events.iter_lines() if line[:6] == "data: "]
        assert states[-1]["status"] == "done", states[-1]
        transcript: dict[str, Any] = client.get(f"/api/jobs/{job['id']}/transcript").json()
    return transcript


@pytest.mark.req("TR-TEC-400.1")
def test_a_full_job_with_the_real_models_needs_no_network(
    tmp_path: Path,
    no_network: list[object],
    reference_recording: Callable[[str], Recording],
) -> None:
    transcript = _transcribe(tmp_path, reference_recording("summre-fr"))
    assert transcript["words"]
    assert no_network == []


@pytest.mark.req("TR-FUN-180.2")
@pytest.mark.parametrize(("recording_id", "language"), [("summre-fr", "fr"), ("ami-en", "en")])
def test_each_language_is_transcribed_in_that_language_with_realigned_words(
    tmp_path: Path,
    no_network: list[object],
    reference_recording: Callable[[str], Recording],
    recording_id: str,
    language: str,
) -> None:
    recording = reference_recording(recording_id)
    transcript = _transcribe(tmp_path, recording)
    assert transcript["meta"]["language"] == language
    assert transcript["meta"]["language_source"] == "detected"
    words = transcript["words"]
    assert len(words) > 100  # 2.5 minutes of lively talk
    assert all(0 <= w["s"] <= w["e"] <= transcript["duration"] for w in words)
    assert len({(w["s"], w["e"]) for w in words}) > 0.9 * len(words)  # word times, not segments
    reference = json.loads(recording.reference().read_text(encoding="utf-8"))
    said = {t.lower().strip(".,?!") for g in reference["segments"] for t in g["text"].split()}
    heard = [w["w"].lower().strip(".,?!") for w in words]
    assert sum(h in said for h in heard) > 0.5 * len(heard)  # mostly words of the reference
