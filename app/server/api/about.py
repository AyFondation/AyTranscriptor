"""
version: 1
path: app/server/api/about.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-690, TR-TEC-800, TR-FUN-950
Description: routes of the inventory — what the application runs, with versions and
             licences, and its CycloneDX file to download.
"""

from typing import Any, cast

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.server.models.about import About

router = APIRouter(prefix="/api/about", tags=["about"])

SBOM_MEDIA_TYPE = "application/vnd.cyclonedx+json"
SBOM_FILENAME = "aytranscriptor-sbom.cdx.json"


@router.get("", operation_id="getAbout")
def get_about(request: Request) -> About:
    """The application, its libraries, system components and models.

    Requirements: TR-TEC-690, TR-TEC-800, TR-FUN-950
    """
    return cast(About, request.app.state.about)


@router.get(
    "/sbom.json",
    operation_id="getSbom",
    response_class=JSONResponse,
    responses={200: {"description": "CycloneDX 1.6 JSON", "content": {SBOM_MEDIA_TYPE: {}}}},
)
def get_sbom(request: Request) -> JSONResponse:
    """The inventory as a CycloneDX file, downloaded.

    Requirements: TR-TEC-690, TR-FUN-950
    """
    return JSONResponse(
        cast(dict[str, Any], request.app.state.sbom),
        media_type=SBOM_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{SBOM_FILENAME}"'},
    )
