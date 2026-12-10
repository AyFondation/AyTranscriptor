"""
version: 3
path: tests/deploy/test_image.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-600, TR-TEC-670, TR-TEC-690, TR-TEC-800
Description: the built image (`make image`), run with docker on the host — non-root, offline
             start serving the UI and /api/health, every catalogue model present read-only, no
             token left in the image, the build-time inventory holding every installed package
             and ffmpeg; the torch build of each variant, the GPU image using the GPU and listing
             CUDA / cuDNN; the licences of what each image ships judged by licences.toml.
             Skipped when docker, the image or a GPU is absent (devcontainer).
"""

import json
import shutil
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.server.config import CATALOGUE_FILE
from app.server.models.catalogue import load_catalogue
from app.server.services.models import snapshot_dir
from tests.test_licences_compatible import refused

pytestmark = pytest.mark.functional

IMAGE = "aytranscriptor:cpu"
GPU_IMAGE = "aytranscriptor:gpu"
CATALOGUE = load_catalogue(CATALOGUE_FILE)


def _run_docker(*args: str, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    """The only process this module starts: the docker client, with an argument list."""
    docker = shutil.which("docker")
    assert docker is not None
    return subprocess.run(
        [docker, *args], capture_output=True, text=True, timeout=timeout, check=False
    )


def _docker(*args: str, check: bool = True) -> str:
    result = _run_docker(*args)
    if check:
        assert result.returncode == 0, result.stderr
    return result.stdout


def _built(tag: str, target: str) -> str:
    if shutil.which("docker") is None:
        pytest.skip("docker not installed (runs on the host)")
    if _run_docker("image", "inspect", tag).returncode:  # built by make, never by the tests
        pytest.skip(f"{tag} not built (make {target})")
    return tag


@pytest.fixture(scope="module")
def image() -> str:
    return _built(IMAGE, "image")


@pytest.fixture(scope="module")
def gpu_image() -> str:
    tag = _built(GPU_IMAGE, "image-gpu")
    if shutil.which("nvidia-smi") is None:
        pytest.skip("no NVIDIA GPU on this host")
    return tag


@pytest.fixture(scope="module")
def offline_container(image: str) -> Iterator[str]:
    """The image started without any network, until /api/health answers."""
    name = _docker("run", "-d", "--network", "none", image).strip()
    probe = "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
    try:
        deadline = time.monotonic() + 180
        while _run_docker("exec", name, "python", "-c", probe).returncode != 0:
            assert time.monotonic() < deadline, _docker("logs", name, check=False)
            time.sleep(2)
        yield name
    finally:
        _docker("rm", "-f", name, check=False)


def _python(container_or_image: str, code: str, run: bool = False) -> str:
    if run:
        return _docker("run", "--rm", "--network", "none", container_or_image, "python", "-c", code)
    return _docker("exec", container_or_image, "python", "-c", code)


@pytest.mark.req("TR-TEC-600.1", "TR-TEC-670.1")
def test_offline_container_serves_the_ui_and_health(offline_container: str) -> None:
    page = _python(
        offline_container,
        "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/').read()"
        ".decode())",
    )
    assert "<html" in page.lower()


@pytest.mark.req("TR-TEC-670.1")
def test_image_runs_as_non_root_with_health_check_and_data_volume(image: str) -> None:
    config = json.loads(_docker("image", "inspect", image))[0]["Config"]
    assert config["User"] == "app"
    assert "8000/tcp" in config["ExposedPorts"]
    assert "/api/health" in " ".join(config["Healthcheck"]["Test"])
    assert set(config["Volumes"]) == {"/data"}
    assert _docker("run", "--rm", "--network", "none", image, "id", "-u").strip() != "0"


@pytest.mark.req("TR-TEC-670.3")
def test_every_model_is_in_the_image_read_only_and_no_token_is_left(image: str) -> None:
    snapshots = [str(snapshot_dir(Path("/opt/models"), e)) for e in CATALOGUE.entries]
    report = _python(
        image,
        f"import json, os; print(json.dumps([[p, os.path.isdir(p), os.access(p, os.W_OK)] "
        f"for p in {snapshots!r}] + [os.path.exists('/srv/secrets/HF_TOKEN')]))",
        run=True,
    )
    *models, token_file = json.loads(report)
    assert [[p, True, False] for p in snapshots] == models
    assert token_file is False
    history = _docker("history", "--no-trunc", "--format", "{{.CreatedBy}}", image)
    assert "HF_TOKEN=" not in history


@pytest.mark.req("TR-TEC-690.1", "TR-TEC-690.2")
def test_build_inventory_lists_every_installed_package_and_ffmpeg(image: str) -> None:
    report = _python(
        image,
        "import importlib.metadata as md, json, re; "
        "sbom = json.load(open('/srv/sbom.cdx.json')); "
        "refs = {c['bom-ref']: c for c in sbom['components']}; "
        "norm = lambda n: re.sub(r'[-_.]+', '-', n).lower(); "
        "missing = sorted(n for n in {norm(d.metadata['Name']) for d in md.distributions()} "
        "if 'library:' + n not in refs); "
        "print(json.dumps([missing, refs['system:ffmpeg']['version']]))",
        run=True,
    )
    missing, ffmpeg_version = json.loads(report)
    assert missing == []
    assert ffmpeg_version != "unknown"


@pytest.mark.req("TR-TEC-670.2")
def test_default_image_holds_the_cpu_build_of_torch(image: str) -> None:
    version = _python(image, "import torch; print(torch.__version__)", run=True).strip()
    assert version.endswith("+cpu")


@pytest.mark.req("TR-TEC-670.2", "TR-TEC-690.2")
def test_gpu_image_uses_the_gpu_and_lists_cuda_and_cudnn(gpu_image: str) -> None:
    report = _docker(
        "run",
        "--rm",
        "--network",
        "none",
        "--gpus",
        "all",
        gpu_image,
        "python",
        "-c",
        "import json, torch; sbom = json.load(open('/srv/sbom.cdx.json')); "
        "refs = {c['bom-ref']: c['version'] for c in sbom['components']}; "
        "print(json.dumps([torch.__version__, torch.cuda.is_available(), "
        "refs.get('system:CUDA'), refs.get('system:cuDNN')]))",
    )
    version, available, cuda, cudnn = json.loads(report)
    assert version.endswith("+cu128") and available is True
    assert cuda and cudnn


def _licence(component: dict[str, object]) -> str:
    """Back from the CycloneDX form: expression, name, or none declared."""
    licences = component.get("licenses")
    if not isinstance(licences, list) or not licences:
        return "unknown"
    first = licences[0]
    return str(first.get("expression") or first["license"]["name"])


@pytest.mark.req("TR-TEC-800.3")
@pytest.mark.parametrize(("tag", "target"), [(IMAGE, "image"), (GPU_IMAGE, "image-gpu")])
def test_every_library_shipped_in_the_image_has_an_accepted_licence(tag: str, target: str) -> None:
    sbom = json.loads(
        _docker(
            "run", "--rm", "--network", "none", _built(tag, target), "cat", "/srv/sbom.cdx.json"
        )
    )
    libraries = [
        (c["name"], c["version"], _licence(c))
        for c in sbom["components"]
        if c["bom-ref"].startswith("library:")
    ]
    assert libraries
    assert refused(libraries) == []
