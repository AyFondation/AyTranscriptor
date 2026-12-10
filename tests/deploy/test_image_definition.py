"""
version: 1
path: tests/deploy/test_image_definition.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-360, TR-TEC-670, TR-TEC-690
Description: what docker/Dockerfile declares, read without building it — runtime user, port,
             health check, the /data volume only, secrets path, application variables, models
             fetched with a build secret, inventory written at build time. The built image is
             checked by tests/deploy/test_image.py.
"""

import ipaddress
import re

import pytest

from app.server.config import REPO_ROOT, env_var_names

pytestmark = [pytest.mark.unit, pytest.mark.static]  # inspect files, run no product code

DOCKERFILE = (REPO_ROOT / "docker" / "Dockerfile").read_text(encoding="utf-8")
# One entry per instruction, continuation lines joined, comments dropped.
INSTRUCTIONS = [
    " ".join(part.strip() for part in block.split("\\\n"))
    for block in re.split(
        r"\n(?=[A-Z]+ )",
        "\n".join(line for line in DOCKERFILE.splitlines() if not line.startswith("#")),
    )
    if block.strip()
]
RUNTIME = INSTRUCTIONS[max(i for i, s in enumerate(INSTRUCTIONS) if s.startswith("FROM ")) :]


def _env(stage: list[str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for instruction in stage:
        if instruction.startswith("ENV "):
            values.update(re.findall(r'(\w+)=("[^"]*"|\S+)', instruction[4:]))
    return {k: v.strip('"') for k, v in values.items()}


@pytest.mark.req("TR-TEC-670.1")
def test_runtime_stage_is_non_root_on_port_8000_with_health_check_and_data_volume() -> None:
    assert "USER app" in RUNTIME
    assert "EXPOSE 8000" in RUNTIME
    assert 'VOLUME ["/data"]' in RUNTIME
    assert [s for s in RUNTIME if s.startswith("VOLUME")] == ['VOLUME ["/data"]']
    health = next(s for s in RUNTIME if s.startswith("HEALTHCHECK"))
    assert "/api/health" in health
    assert "WORKDIR /srv" in RUNTIME  # secrets read from /srv/secrets (REPO_ROOT/secrets)


@pytest.mark.req("TR-TEC-360.1")
def test_image_sets_only_the_deployment_variables_and_runs_offline() -> None:
    application = {k: v for k, v in _env(RUNTIME).items() if k in env_var_names()}
    # every interface of the container: Docker publishes the port
    assert ipaddress.ip_address(application.pop("TRANSCRIPTOR_HOST")).is_unspecified
    assert application == {
        "TRANSCRIPTOR_PORT": "8000",
        "TRANSCRIPTOR_DATA_DIR": "/data",
        "TRANSCRIPTOR_MODELS_DIR": "/opt/models",
        "TRANSCRIPTOR_OFFLINE": "true",
    }
    others = {k for k in _env(RUNTIME) if k.startswith("TRANSCRIPTOR_")} - application.keys()
    assert others == {"TRANSCRIPTOR_HOST"}


@pytest.mark.req("TR-TEC-670.3")
def test_models_are_fetched_at_build_time_with_the_token_as_a_build_secret() -> None:
    fetch = next(s for s in INSTRUCTIONS if "app.server.build models" in s)
    assert "--mount=type=secret,id=HF_TOKEN,target=/srv/secrets/HF_TOKEN" in fetch
    assert "COPY --from=models /opt/models /opt/models" in RUNTIME
    assert any("chmod -R a-w /opt/models" in s for s in RUNTIME)  # read-only
    for instruction in INSTRUCTIONS:  # never an argument, a variable or a copied file
        if instruction.split()[0] in {"ARG", "ENV", "COPY", "ADD"}:
            assert "TOKEN" not in instruction and "secrets" not in instruction, instruction


@pytest.mark.req("TR-TEC-690.1")
def test_inventory_is_written_at_build_time_in_the_runtime_stage() -> None:
    assert any("python -m app.server.build sbom /srv/sbom.cdx.json" in s for s in RUNTIME)
