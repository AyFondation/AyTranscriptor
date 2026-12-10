"""
version: 1
path: tests/server/unit/test_recordings.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-570
Description: the reference recordings — the committed list (sources pinned, licences, two
             corpora, 2-3 minute excerpts), files kept out of git and images, a source with
             another SHA-256 refused and removed, the excerpt and its human reference built from
             corpus files (small parquet files written by the test), a missing excerpt skipping
             its test.
"""

import hashlib
import json
import re
import wave
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from app.server.config import REPO_ROOT
from tests.conftest import find_recording
from tests.recordings import Altered, Recording, Source, build, checked, load, main
from tests.server.fakes import tone

pytestmark = pytest.mark.unit


@pytest.mark.static
@pytest.mark.req("TR-TEC-570.1", "TR-TEC-570.2")
def test_the_list_pins_two_licensed_excerpts_of_two_to_three_minutes() -> None:
    recordings = load()
    assert {(r.corpus, r.language, r.licence) for r in recordings} >= {
        ("SUMM-RE", "fr", "CC-BY-SA-4.0"),
        ("AMI", "en", "CC-BY-4.0"),
    }
    for r in recordings:
        assert 120 <= r.end - r.start <= 180, r.id
        assert (
            r.meeting
            and r.corpus in r.attribution
            and r.licence.replace("-", " ")[:5] in (r.attribution.replace("-", " "))
        )
        for s in r.sources:
            assert re.fullmatch(r"[0-9a-f]{40}", s.revision), s
            assert re.fullmatch(r"[0-9a-f]{64}", s.sha256), s
            assert s.dataset.count("/") == 1 and s.file


@pytest.mark.static
@pytest.mark.req("TR-TEC-570.4")
def test_recordings_never_reach_git_or_an_image() -> None:
    ignored = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "/test-recordings/" in ignored
    allowed = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert "**" in allowed  # an allow-list: only the lines starting with "!" are sent
    assert not [line for line in allowed if line.startswith("!") and "record" in line]


def _source(path: Path, role: str = "tracks") -> Source:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return Source(role, "corpus/name", "0" * 40, path.name, digest)


def _copying(files: dict[str, Path]) -> Any:
    """A fetch that 'downloads' local files into the target directory."""

    def fetch(source: Source, directory: Path) -> Path:
        target = directory / ".sources" / source.file
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(files[source.file].read_bytes())
        return target

    return fetch


@pytest.mark.req("TR-TEC-570.3")
def test_a_source_with_another_sha256_is_refused_and_removed(tmp_path: Path) -> None:
    original = tmp_path / "shard.parquet"
    original.write_bytes(b"the pinned content")
    source = _source(original)
    fetch = _copying({"shard.parquet": original})
    kept = checked(source, tmp_path / "out", fetch)
    assert kept.read_bytes() == b"the pinned content"
    original.write_bytes(b"something else")
    with pytest.raises(Altered, match="expected"):
        checked(source, tmp_path / "out", fetch)
    assert not kept.exists()


def _summre_shard(tmp_path: Path) -> Path:
    tracks = []
    for spk, seconds in (("A", 4.0), ("B", 4.0)):
        audio = tone(tmp_path / f"{spk}.wav", seconds=seconds).read_bytes()
        segment = {
            "start": 1.0 if spk == "A" else 2.6,
            "end": 2.0 if spk == "A" else 3.6,
            "transcript": "bonjour tous" if spk == "A" else "salut",
            "words": [
                {"word": "bonjour", "start": 1.0, "end": 1.5},
                {"word": "tous", "start": 1.5, "end": 2.0},
            ]
            if spk == "A"
            else [{"word": "salut", "start": 2.6, "end": 3.6}],
        }
        tracks.append(
            {
                "meeting_id": "001a",
                "speaker_id": spk,
                "audio": {"bytes": audio, "path": f"{spk}.wav"},
                "segments": [segment],
            }
        )
    tracks.append({**tracks[0], "meeting_id": "999z"})  # another meeting, left out
    path = tmp_path / "dev.parquet"
    pq.write_table(pa.Table.from_pylist(tracks), path)
    return path


def _duration(wav: Path) -> float:
    with wave.open(str(wav), "rb") as w:
        assert (w.getnchannels(), w.getframerate()) == (1, 16_000)
        return w.getnframes() / w.getframerate()


@pytest.mark.req("TR-TEC-570.5", "TR-TEC-570.3")
def test_a_summre_excerpt_mixes_the_voices_with_their_words(tmp_path: Path) -> None:
    shard = _summre_shard(tmp_path)
    r = Recording("t-fr", "SUMM-RE", "fr", "001a", 0.5, 3.0, "CC-BY-SA-4.0", "SUMM-RE x", (
        _source(shard),
    ))  # fmt: skip
    out = tmp_path / "out"
    build(r, out, _copying({shard.name: shard}))
    assert _duration(r.wav(out)) == pytest.approx(2.5, abs=0.01)
    ref = json.loads(r.reference(out).read_text(encoding="utf-8"))
    assert (ref["id"], ref["language"], ref["duration"]) == ("t-fr", "fr", 2.5)
    assert ref["turns"] == [{"spk": "A", "s": 0.5, "e": 1.5}, {"spk": "B", "s": 2.1, "e": 2.5}]
    assert [w["w"] for w in ref["words"]] == ["bonjour", "tous"]  # «salut» ends after the cut
    assert ref["words"][0] == {"spk": "A", "s": 0.5, "e": 1.0, "w": "bonjour"}
    assert [s["text"] for s in ref["segments"]] == ["bonjour tous"]


@pytest.mark.req("TR-TEC-570.5")
def test_an_ami_excerpt_takes_the_meeting_mix_its_turns_and_its_text(tmp_path: Path) -> None:
    audio = tone(tmp_path / "mix.wav", seconds=5.0).read_bytes()
    mix = tmp_path / "mix.parquet"
    rows = [
        {
            "audio": {"bytes": audio, "path": name},
            "timestamps_start": [0.2, 1.0, 3.0],
            "timestamps_end": [0.8, 2.5, 4.5],
            "speakers": ["M1", "F2", "M1"],
        }
        for name in ("OTHER1a.Mix-Headset.wav", "ES2004a.Mix-Headset.wav")
    ]
    pq.write_table(pa.Table.from_pylist(rows), mix)
    text = tmp_path / "text.parquet"
    said = [("ES2004a", "F2", 1.0, 2.5, "OKAY SO"), ("ES2004a", "M1", 3.0, 4.5, "YEAH")]
    said.append(("OTHER1a", "F2", 1.0, 2.0, "NOT THIS ONE"))
    pq.write_table(
        pa.Table.from_pylist(
            [
                {"meeting_id": m, "speaker_id": s, "begin_time": b, "end_time": e, "text": t}
                for m, s, b, e, t in said
            ]
        ),
        text,
    )
    r = Recording("t-en", "AMI", "en", "ES2004a", 0.5, 3.5, "CC-BY-4.0", "AMI x", (
        _source(mix, "mix"), _source(text, "text"),
    ))  # fmt: skip
    out = tmp_path / "out"
    build(r, out, _copying({mix.name: mix, text.name: text}))
    assert _duration(r.wav(out)) == pytest.approx(3.0, abs=0.01)
    ref = json.loads(r.reference(out).read_text(encoding="utf-8"))
    assert ref["turns"] == [
        {"spk": "M1", "s": 0.0, "e": 0.3},
        {"spk": "F2", "s": 0.5, "e": 2.0},
        {"spk": "M1", "s": 2.5, "e": 3.0},
    ]
    assert [s["text"] for s in ref["segments"]] == ["OKAY SO"]  # «YEAH» is mostly after the cut
    assert ref["words"] == []


@pytest.mark.req("TR-TEC-570.3")
def test_the_command_stops_at_a_refused_source(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def altered(source: Source, directory: Path) -> Path:
        path = directory / "fake.parquet"
        path.write_bytes(b"not the pinned file")
        return path

    assert main([], tmp_path, altered) == 1
    assert "refused:" in capsys.readouterr().err
    assert not (tmp_path / "fake.parquet").exists()


@pytest.mark.req("TR-TEC-570.6")
def test_a_missing_excerpt_skips_its_test_with_the_command_to_run(tmp_path: Path) -> None:
    with pytest.raises(pytest.skip.Exception, match="run `make test-recordings`"):
        find_recording("summre-fr", tmp_path)
