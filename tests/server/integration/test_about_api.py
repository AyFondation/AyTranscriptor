"""
version: 1
path: tests/server/integration/test_about_api.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-690, TR-TEC-800
Description: the inventory routes in-process — the inventory computed at start-up from the
             installed packages, ffmpeg (a fake here) and the catalogue, and the CycloneDX
             file downloaded.
"""

import importlib.metadata as md
from pathlib import Path

import httpx
import pytest

from app.server.adapters.system import Program
from app.server.main import create_app
from tests.helpers import make_settings

pytestmark = pytest.mark.integration


@pytest.fixture
async def client(tmp_path: Path) -> httpx.AsyncClient:
    app = create_app(make_settings(tmp_path), ffmpeg=lambda: Program("7.1", "LGPL-2.1-or-later"))
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.mark.req("TR-TEC-690.4", "TR-TEC-800.2")
async def test_about_returns_the_inventory(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/about")
    assert r.status_code == 200
    about = r.json()
    assert about["application"]["licence"] == "GPL-3.0-or-later"
    by_name = {c["name"]: c for c in about["components"]}
    assert by_name["fastapi"] == {
        "kind": "library",
        "name": "fastapi",
        "version": md.version("fastapi"),
        "licence": "MIT",
    }
    assert by_name["ffmpeg"]["version"] == "7.1"
    assert by_name["Systran/faster-whisper-large-v3"]["kind"] == "model"


@pytest.mark.req("TR-TEC-690.4")
async def test_sbom_is_downloaded_as_a_cyclonedx_file(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/about/sbom.json")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/vnd.cyclonedx+json"
    assert r.headers["content-disposition"] == (
        'attachment; filename="aytranscriptor-sbom.cdx.json"'
    )
    bom = r.json()
    assert bom["bomFormat"] == "CycloneDX"
    assert bom["metadata"]["component"]["name"] == "aytranscriptor"
    about = (await client.get("/api/about")).json()
    assert len(bom["components"]) == len(about["components"])
