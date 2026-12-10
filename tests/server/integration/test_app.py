"""
version: 5
path: tests/server/integration/test_app.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-280, TR-TEC-290, TR-TEC-750, TR-FUN-970
Description: the FastAPI app in-process — health route, UI served at / without shadowing
             /api and never kept by the browser without checking, storage directories created
             at startup from Settings, explicit operation names of the routes.
"""

import re

import httpx
import pytest
from fastapi import FastAPI

from app.server.config import Settings

pytestmark = pytest.mark.integration


@pytest.mark.req("TR-TEC-280.1")
async def test_health(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


@pytest.mark.req("TR-TEC-280.3")
async def test_ui_served_at_root(client: httpx.AsyncClient) -> None:
    r = await client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "Transcripteur" in r.text


@pytest.mark.req("TR-FUN-970.1")
@pytest.mark.parametrize("path", ["/", "/index.html", "/js/app.js", "/js/api.js", "/css/app.css"])
async def test_ui_files_are_checked_by_the_browser_before_reuse(
    client: httpx.AsyncClient, path: str
) -> None:
    r = await client.get(path)
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-cache"
    again = await client.get(path, headers={"if-none-match": r.headers["etag"]})
    assert again.status_code == 304  # unchanged: nothing downloaded again


@pytest.mark.req("TR-TEC-290.4")
async def test_startup_creates_storage_dirs(app: FastAPI, settings: Settings) -> None:
    assert not settings.data_dir.exists()
    async with app.router.lifespan_context(app):
        assert settings.data_dir.is_dir()
        assert settings.models_dir.is_dir()


@pytest.mark.req("TR-TEC-280.3")
async def test_unknown_api_route_is_not_answered_by_the_ui(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/unknown")
    assert r.status_code == 404
    assert "text/html" not in r.headers["content-type"]
    assert r.json() == {"detail": "Not Found"}


@pytest.mark.req("TR-TEC-750.4")
def test_every_route_names_its_operation_in_camel_case(app: FastAPI) -> None:
    operations = [
        (path, method, operation.get("operationId", ""))
        for path, item in app.openapi()["paths"].items()
        for method, operation in item.items()
    ]
    assert operations
    generated = [o for o in operations if not re.fullmatch(r"[a-z]+(?:[A-Z][a-z0-9]*)*", o[2])]
    assert generated == []  # FastAPI's own ids look like `health_api_health_get`
