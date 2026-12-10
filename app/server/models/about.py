"""
version: 2
path: app/server/models/about.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-690, TR-TEC-800, TR-FUN-950, TR-FUN-190
Description: the inventory of everything the application runs, as the «À propos» screen
             shows it: the application, the Python libraries, the system components and the
             catalogue models, the synthesis engine and the voices of the example's sound,
             each with its version and licence.
"""

from typing import Literal

from pydantic import BaseModel

Kind = Literal["application", "library", "system", "model", "example"]
UNKNOWN = "unknown"  # version or licence not declared / component not found


class Component(BaseModel):
    """One thing the application runs or ships. For a model, `name` is its Hugging Face id
    and `version` its pinned revision; `example`: the engine and voices of the example's sound.

    Requirements: TR-TEC-690, TR-FUN-950, TR-FUN-190
    """

    kind: Kind
    name: str
    version: str
    licence: str


class About(BaseModel):
    """The application and every component it runs, libraries sorted by name.

    Requirements: TR-TEC-690, TR-TEC-800, TR-FUN-950
    """

    application: Component
    components: list[Component]
