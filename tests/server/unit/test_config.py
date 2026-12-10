"""
version: 7
path: tests/server/unit/test_config.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-300, TR-TEC-310, TR-TEC-320, TR-TEC-330, TR-TEC-340, TR-TEC-440
Description: configuration rules — defaults, precedence, validation, secrets only in
             secrets/ (git, Docker and Claude Code kept out; /srv/secrets in containers),
             the guard that keeps .env.example in sync with Settings, test isolation and
             the single reader of the environment.
"""

import json
import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.server import config
from app.server.config import REPO_ROOT, Settings, env_var_names, secret_names
from tests.helpers import isolate_environment, make_settings

pytestmark = pytest.mark.unit

ENV_EXAMPLE = REPO_ROOT / ".env.example"
KEY_LINE = re.compile(r"^#?\s*([A-Z][A-Z0-9_]*)=", re.MULTILINE)


def _secrets(tmp_path: Path, **files: str) -> Path:
    d = tmp_path / "secrets"
    d.mkdir(exist_ok=True)
    for name, value in files.items():
        (d / name).write_text(value, encoding="utf-8")
    return d


def _env(tmp_path: Path, content: str) -> Path:
    f = tmp_path / ".env"
    f.write_text(content, encoding="utf-8")
    return f


@pytest.mark.req("TR-TEC-310.1")
def test_defaults(tmp_path: Path) -> None:
    s = make_settings(tmp_path)
    assert s.language == "fr"
    assert s.whisper_model is None  # the catalogue default applies (TR-TEC-370.3)
    assert s.device == "auto"
    assert s.low_confidence == 0.6
    assert s.overlap_separation is False
    assert s.offline is False
    assert s.hf_token is None


@pytest.mark.req("TR-TEC-440.1")
def test_run_directly_the_server_listens_on_this_machine_only(tmp_path: Path) -> None:
    assert make_settings(tmp_path).host == "127.0.0.1"
    dockerfile = (REPO_ROOT / "docker" / "Dockerfile").read_text(encoding="utf-8")
    assert "TRANSCRIPTOR_HOST=0.0.0.0" in dockerfile  # inside the container only
    others = [*REPO_ROOT.glob("k8s/**/*.yaml"), REPO_ROOT / ".env.example"]
    every_interface = re.compile(r"\b0\.0\.0\.0\b")
    assert not [p for p in others if every_interface.search(p.read_text(encoding="utf-8"))]


@pytest.mark.req("TR-TEC-320.1", "TR-TEC-320.2")
def test_env_example_lists_exactly_the_non_secret_settings() -> None:
    keys = set(KEY_LINE.findall(ENV_EXAMPLE.read_text(encoding="utf-8")))
    assert keys == env_var_names()
    assert not keys & secret_names()


@pytest.mark.req("TR-TEC-320.2")
def test_hf_token_is_a_secret() -> None:
    assert secret_names() == {"HF_TOKEN"}


@pytest.mark.req("TR-TEC-310.1")
def test_secret_read_from_secrets_dir(tmp_path: Path) -> None:
    s = Settings(_env_file=None, _secrets_dir=_secrets(tmp_path, HF_TOKEN="hf_abc\n"))
    assert s.hf_token is not None
    assert s.hf_token.get_secret_value() == "hf_abc"


@pytest.mark.req("TR-TEC-330.1")
def test_secret_in_env_file_is_rejected(tmp_path: Path) -> None:
    env = _env(tmp_path, "HF_TOKEN=hf_abc\n")
    with pytest.raises(ValueError, match="secrets/"):
        Settings(_env_file=env, _secrets_dir=_secrets(tmp_path))


@pytest.mark.req("TR-TEC-310.1")
def test_env_file_overrides_defaults(tmp_path: Path) -> None:
    env = _env(tmp_path, "TRANSCRIPTOR_LANGUAGE=en\n")
    assert Settings(_env_file=env, _secrets_dir=_secrets(tmp_path)).language == "en"


@pytest.mark.req("TR-TEC-310.1")
def test_environment_overrides_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = _env(tmp_path, "TRANSCRIPTOR_DEVICE=cpu\n")
    monkeypatch.setenv("TRANSCRIPTOR_DEVICE", "cuda")
    assert Settings(_env_file=env, _secrets_dir=_secrets(tmp_path)).device == "cuda"


@pytest.mark.req("TR-TEC-310.3")
def test_empty_value_means_default(tmp_path: Path) -> None:
    env = _env(tmp_path, "TRANSCRIPTOR_PORT=\n")
    assert Settings(_env_file=env, _secrets_dir=_secrets(tmp_path)).port == 8000


@pytest.mark.req("TR-TEC-330.2")
def test_token_is_not_leaked_in_repr(tmp_path: Path) -> None:
    s = Settings(_env_file=None, _secrets_dir=_secrets(tmp_path, HF_TOKEN="hf_secret_value"))
    assert "hf_secret_value" not in repr(s)


@pytest.mark.req("TR-TEC-310.2")
@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("TRANSCRIPTOR_DEVICE", "tpu"),
        ("TRANSCRIPTOR_LOW_CONFIDENCE", "1.5"),
        ("TRANSCRIPTOR_PORT", "0"),
    ],
)
def test_invalid_values_are_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        make_settings(tmp_path)


@pytest.mark.static
@pytest.mark.req("TR-TEC-300.1")
def test_only_config_reads_the_environment() -> None:
    readers = sorted(
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "app").rglob("*.py")
        if path.name != "config.py"
        and re.search(r"\bos\.(environ|getenv)\b|\bfrom os import\b", path.read_text("utf-8"))
    )
    assert readers == []


@pytest.mark.req("TR-TEC-340.1")
def test_test_settings_ignore_local_env_secrets_and_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    local = tmp_path / "local"
    (local / "secrets").mkdir(parents=True)
    (local / "secrets" / "HF_TOKEN").write_text("hf_local", encoding="utf-8")
    (local / ".env").write_text("TRANSCRIPTOR_LANGUAGE=en\n", encoding="utf-8")
    monkeypatch.setitem(Settings.model_config, "env_file", local / ".env")  # a developer's
    monkeypatch.setitem(Settings.model_config, "secrets_dir", local / "secrets")  # repo
    monkeypatch.setenv("TRANSCRIPTOR_DEVICE", "cuda")
    monkeypatch.setenv("HF_TOKEN", "hf_shell")
    assert Settings().language == "en"  # what the application would see
    isolate_environment(monkeypatch)  # what every test gets (autouse fixture)
    s = make_settings(tmp_path / "test")
    assert (s.language, s.device, s.hf_token) == ("fr", "auto", None)
    assert s.data_dir.is_relative_to(tmp_path) and s.models_dir.is_relative_to(tmp_path)


@pytest.mark.static
@pytest.mark.req("TR-TEC-330.3")
def test_secrets_are_kept_out_of_git_docker_and_claude_code() -> None:
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "secrets/" in [line.split("#")[0].strip() for line in gitignore]
    dockerignore = [
        line.strip()
        for line in (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    assert dockerignore[0] == "**"  # allow-list: nothing is sent unless re-included
    assert not [line for line in dockerignore if line.startswith("!") and "secrets" in line]
    settings = json.loads((REPO_ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
    assert "Read(**/secrets/**)" in settings["permissions"]["deny"]


@pytest.mark.static
@pytest.mark.req("TR-TEC-330.4")
def test_containers_read_secrets_from_srv_secrets() -> None:
    assert config.SECRETS_DIR == REPO_ROOT / "secrets"
    dockerfile = (REPO_ROOT / "docker/Dockerfile").read_text(encoding="utf-8")
    assert "WORKDIR /srv\n" in dockerfile and " app/ /srv/app/\n" in dockerfile  # REPO_ROOT=/srv
    deployment = (REPO_ROOT / "k8s/base/deployment.yaml").read_text(encoding="utf-8")
    assert re.search(r"mountPath: /srv/secrets\b", deployment)
