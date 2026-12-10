"""
version: 2
path: app/server/api/models.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-370, TR-FUN-270, TR-TEC-390, TR-FUN-180
Description: routes of the model catalogue — list the models with their availability and
             current choice, choose the speech model of the next recordings; read and choose
             the language of the next recordings (found automatically, or forced).
"""

from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, Request

from app.server.models.catalogue import LanguageSetting, ModelChoice, ModelList
from app.server.services.models import ModelService, ModelUnavailable, UnknownModel

router = APIRouter(prefix="/api/models", tags=["models"])


def _service(request: Request) -> ModelService:
    return cast(ModelService, request.app.state.models)


Service = Annotated[ModelService, Depends(_service)]


@router.get("", operation_id="listModels")
def list_models(service: Service) -> ModelList:
    """Every catalogue model, available or not, with the current choice of each role.

    Requirements: TR-TEC-370, TR-FUN-270
    """
    return service.listing()


@router.put(
    "/current",
    operation_id="chooseModel",
    responses={
        404: {"description": "No speech model of the catalogue has this key"},
        409: {"description": "The model is not present: it would need the internet"},
    },
)
def choose_model(choice: ModelChoice, service: Service) -> ModelList:
    """Choose the speech model of the next recordings; kept across restarts.

    Requirements: TR-FUN-270
    """
    try:
        return service.choose(choice.key)
    except UnknownModel as e:
        raise HTTPException(404, f"unknown speech model: {choice.key}") from e
    except ModelUnavailable as e:
        raise HTTPException(409, f"model not available offline: {choice.key}") from e


@router.get("/language", operation_id="getLanguage")
def get_language(service: Service) -> LanguageSetting:
    """The language of the next recordings: `auto` (found by the server), `fr` or `en`.

    Requirements: TR-TEC-390, TR-FUN-180
    """
    return service.language()


@router.put("/language", operation_id="chooseLanguage")
def choose_language(choice: LanguageSetting, service: Service) -> LanguageSetting:
    """Force the language of the next recordings, or let the server find it (`auto`); kept
    across restarts. Any other value is refused (422).

    Requirements: TR-TEC-390, TR-FUN-180
    """
    return service.choose_language(choice)
