"""
version: 1
path: tools/ay-integrity/tests/fixtures/api/shop/main.py
project: AyFondation/ay-integrity
requirements: XX-FUN-100
Description: fixture application factory.
"""

from fastapi import FastAPI

from shop.api import router


def health() -> dict[str, str]:
    """Requirements: XX-FUN-100"""
    return {"status": "ok"}


def create_app() -> FastAPI:
    """Requirements: XX-FUN-100"""
    app = FastAPI(title="Shop", version="1.0.0")
    app.include_router(router)
    app.add_api_route("/api/health", health, methods=["GET"])
    return app
