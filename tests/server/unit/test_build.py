"""
version: 4
path: tests/server/unit/test_build.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-670, TR-TEC-690, TR-TEC-140, TR-TEC-370
Description: the image build commands — every catalogue model downloaded at its pinned
             revision where availability looks for it, with the token of the settings; the
             CycloneDX inventory file holding every locked package installed here, ffmpeg and
             the models; a refused token stops the download with a clear message. No network:
             the download is a fake.
"""

import importlib.metadata as md
import json
import re
from pathlib import Path

import pytest
from packaging.utils import canonicalize_name
from pydantic import SecretStr

from app.server import build
from app.server.adapters import hub
from app.server.adapters.system import Program
from app.server.config import CATALOGUE_FILE, REPO_ROOT
from app.server.models.catalogue import load_catalogue
from app.server.services.inventory import python_libraries
from app.server.services.models import ModelService
from tests.helpers import make_settings, read_lock

pytestmark = pytest.mark.unit

CATALOGUE = load_catalogue(CATALOGUE_FILE)
HF_FAKE = "fake-value-for-tests"  # stands for the token; never a real one


class FakeHub:
    """Creates the snapshot directory as Hugging Face would, records each call."""

    def __init__(self, misplace: bool = False) -> None:
        self.calls: list[tuple[str, str, Path, str | None]] = []
        self.misplace = misplace

    def __call__(self, hf_id: str, revision: str, cache_dir: Path, token: str | None) -> Path:
        self.calls.append((hf_id, revision, cache_dir, token))
        folder = "elsewhere" if self.misplace else f"models--{hf_id.replace('/', '--')}"
        path = cache_dir / folder / "snapshots" / revision
        path.mkdir(parents=True)
        return path


@pytest.mark.req("TR-TEC-670.3")
def test_every_catalogue_model_is_fetched_at_its_pinned_revision(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, hf_token=SecretStr(HF_FAKE))
    fake = FakeHub()
    target = tmp_path / "image-models"

    assert build.main(["models", str(target)], settings=settings, download=fake) == 0

    assert fake.calls == [(e.hf_id, e.revision, target, HF_FAKE) for e in CATALOGUE.entries]
    service = ModelService(make_settings(tmp_path, models_dir=target), CATALOGUE)
    assert all(service.available(e) for e in CATALOGUE.entries)


@pytest.mark.req("TR-TEC-370.4")
def test_without_a_target_the_models_go_where_the_application_looks(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, models_dir=tmp_path / "configured")
    fake = FakeHub()
    assert build.main(["models"], settings=settings, download=fake) == 0
    assert {cache for _, _, cache, _ in fake.calls} == {settings.models_dir}
    assert all(ModelService(settings, CATALOGUE).available(e) for e in CATALOGUE.entries)


@pytest.mark.req("TR-TEC-670.3")
def test_without_token_public_models_are_fetched_anonymously(tmp_path: Path) -> None:
    fake = FakeHub()
    build.main(["models", str(tmp_path / "m")], settings=make_settings(tmp_path), download=fake)
    assert {token for *_, token in fake.calls} == {None}


@pytest.mark.req("TR-TEC-670.3")
def test_a_snapshot_outside_the_cache_layout_fails_the_build(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="snapshot not in"):
        build.main(
            ["models", str(tmp_path / "m")],
            settings=make_settings(tmp_path),
            download=FakeHub(misplace=True),
        )


@pytest.mark.req("TR-TEC-670.3", "TR-TEC-370.2")
def test_hub_download_pins_the_revision_and_skips_other_frameworks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, object] = {}

    def snapshot_download(**kwargs: object) -> str:
        seen.update(kwargs)
        return str(tmp_path / "snapshot")

    monkeypatch.setattr(hub, "snapshot_download", snapshot_download)
    entry = CATALOGUE.default("speech")

    path = hub.download(entry.hf_id, entry.revision, tmp_path, HF_FAKE)

    assert path == tmp_path / "snapshot"
    assert seen["repo_id"] == entry.hf_id
    assert seen["revision"] == entry.revision
    assert re.fullmatch(r"[0-9a-f]{40}", str(seen["revision"]))
    assert seen["cache_dir"] == tmp_path
    assert seen["token"] == HF_FAKE
    ignored = seen["ignore_patterns"]
    assert isinstance(ignored, list)
    assert {"*.h5", "*.msgpack", "flax_model*", "tf_model*"} <= set(ignored)


@pytest.mark.req("TR-TEC-690.1", "TR-TEC-690.2", "TR-TEC-690.3")
def test_sbom_file_lists_every_locked_package_ffmpeg_and_the_models(tmp_path: Path) -> None:
    python_libraries.cache_clear()  # computed by this test
    target = tmp_path / "sbom.cdx.json"

    assert build.main(["sbom", str(target)], ffmpeg=lambda: Program("7.1", "GPL-2.0-or-later")) == 0

    document = json.loads(target.read_text(encoding="utf-8"))
    assert document["bomFormat"] == "CycloneDX"
    listed = {c["bom-ref"]: c for c in document["components"]}
    installed = {canonicalize_name(d.metadata["Name"]) for d in md.distributions()}
    locked = set(read_lock(REPO_ROOT / "locks" / "cpu.txt").versions)
    missing = sorted(n for n in locked & installed if f"library:{n}" not in listed)
    assert missing == [], "locked packages missing from the inventory"
    assert listed["system:ffmpeg"]["version"] == "7.1"
    for entry in CATALOGUE.entries:
        assert listed[f"model:{entry.hf_id}"]["version"] == entry.revision


@pytest.mark.req("TR-TEC-140.3")
def test_a_refused_token_stops_the_download_with_a_clear_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def refused(hf_id: str, revision: str, cache_dir: Path, token: str | None) -> Path:
        raise hub.AccessDenied(hf_id)

    code = build.main(
        ["models", str(tmp_path / "m")], settings=make_settings(tmp_path), download=refused
    )
    assert code == 1
    assert "secrets/HF_TOKEN" in capsys.readouterr().err


@pytest.mark.req("TR-TEC-140.3")
@pytest.mark.parametrize("status", [401, 403])
def test_hub_tells_a_refused_access_apart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    import requests
    from huggingface_hub.errors import HfHubHTTPError

    def snapshot_download(**kwargs: object) -> str:
        response = requests.Response()
        response.status_code = status
        raise HfHubHTTPError("refused", response=response)

    monkeypatch.setattr(hub, "snapshot_download", snapshot_download)
    with pytest.raises(hub.AccessDenied):
        hub.download("org/model", "0" * 40, tmp_path, None)
