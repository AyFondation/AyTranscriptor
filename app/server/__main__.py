"""
version: 3
path: app/server/__main__.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-610
Description: entry point `python -m app.server` — host/port come from Settings.
"""

import uvicorn

from app.server.config import get_settings
from app.server.main import create_app


def main() -> None:
    """Serve the application on the configured host and port.

    Requirements: TR-TEC-610
    """
    settings = get_settings()
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
