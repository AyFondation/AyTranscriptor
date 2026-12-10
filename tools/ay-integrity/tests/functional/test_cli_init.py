"""
version: 1
path: tools/ay-integrity/tests/functional/test_cli_init.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-800, AYI-FUN-810, AYI-FUN-820
Description: `ayintegrity init` on new and existing projects — adoption then gates, files
             listed (created / updated / unchanged / skipped with reason), placeholders,
             CLAUDE.md and Makefile blocks between markers, `--force`, `--update-claude`
             with locally edited copies backed up, usage errors.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

from ayintegrity.cli import main

ASSETS = [
    ".claude/skills/requirements/SKILL.md",
    ".claude/skills/requirements/template.md",
    ".claude/skills/traceable-dev/SKILL.md",
    ".claude/rules/requirements.md",
    ".claude/rules/traceability.md",
]
PLACEHOLDER = re.compile(r"\{(prefix|requirements_dir|code_glob|test_glob|project)\}")


def cli(capsys: pytest.CaptureFixture[str], root: Path, *args: str) -> tuple[int, str, str]:
    code = main(["--root", str(root), *args])
    out, err = capsys.readouterr()
    return code, out, err


def read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-800.1")
def test_an_empty_project_adopts_the_tool_and_passes_the_gates(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _out, err = cli(capsys, tmp_path, "init", "--prefix", "XX")
    assert code == 0, err
    assert cli(capsys, tmp_path, "check")[0] == 0
    assert cli(capsys, tmp_path, "trace", "--format-only")[0] == 0


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-810.1")
def test_every_file_is_listed_created_then_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _err = cli(capsys, tmp_path, "init", "--prefix", "XX")
    files = [
        "pyproject.toml",
        *ASSETS,
        "CLAUDE.md",
        "requirements/README.md",
        "Makefile",
        ".gitignore",
        ".claude/ayintegrity-assets.json",
    ]
    assert (code, out.splitlines()) == (0, [f"created   {rel}" for rel in files])
    assert all((tmp_path / rel).is_file() for rel in files)
    code, out, _err = cli(capsys, tmp_path, "init")
    assert out.splitlines() == [
        "skipped   pyproject.toml — [tool.ayintegrity] already configured",
        *[f"unchanged {rel}" for rel in files[1:]],
    ]


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-810.1")
def test_existing_files_are_kept_and_skips_give_the_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
    (tmp_path / "requirements").mkdir()
    (tmp_path / "requirements/README.md").write_text("# Our requirements\n", encoding="utf-8")
    (tmp_path / ".claude/rules").mkdir(parents=True)
    (tmp_path / ".claude/rules/requirements.md").write_text("own rule\n", encoding="utf-8")
    (tmp_path / "Makefile").write_text("check:\n\tpytest\n", encoding="utf-8")
    (tmp_path / ".gitignore").write_text("/.ayintegrity  # already\n", encoding="utf-8")
    code, out, _err = cli(capsys, tmp_path, "init", "--prefix", "XX")
    lines = out.splitlines()
    assert code == 0
    assert "updated   pyproject.toml — [tool.ayintegrity] added" in lines
    assert read(tmp_path, "pyproject.toml").startswith('[project]\nname = "demo"\n\n')
    reason = "exists, differs (`ayintegrity init {}`)"
    assert f"skipped   requirements/README.md — {reason.format('--force')}" in lines
    assert f"skipped   .claude/rules/requirements.md — {reason.format('--update-claude')}" in lines
    assert "skipped   Makefile:check — target already defined" in lines
    assert "updated   Makefile" in lines and "unchanged .gitignore" in lines
    assert read(tmp_path, "requirements/README.md") == "# Our requirements\n"
    assert read(tmp_path, ".claude/rules/requirements.md") == "own rule\n"
    makefile = read(tmp_path, "Makefile")
    assert makefile.startswith("check:\n\tpytest\n\n# ayintegrity:begin\n")
    assert ".PHONY: contracts trace report graph\n" in makefile
    assert "\tayintegrity check" not in makefile


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-810.2")
def test_placeholders_are_filled_from_the_configuration(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "shop"\n', encoding="utf-8")
    (tmp_path / "manage.py").write_text("", encoding="utf-8")
    args = ["init", "--prefix", "SH", "--code-path", "app", "--code-path", "manage.py"]
    assert cli(capsys, tmp_path, *args)[0] == 0
    config = read(tmp_path, "pyproject.toml")
    assert 'code_paths = ["app", "manage.py"]' in config and 'test_paths = ["tests"]' in config
    assert read(tmp_path, ".claude/rules/traceability.md").startswith(
        '---\npaths:\n  - "app/**"\n  - "manage.py"\n  - "tests/**"\n---\n'
    )
    assert '  - "requirements/**"\n' in read(tmp_path, ".claude/rules/requirements.md")
    assert "ids `SH-FUN-…`, `SH-TEC-…`" in read(tmp_path, "CLAUDE.md")
    readme = read(tmp_path, "requirements/README.md")
    assert readme.startswith("<!-- version: 1 | path: requirements/README.md | project: shop -->")
    assert "Prefix `SH`" in readme
    for rel in [*ASSETS, "CLAUDE.md", "requirements/README.md", "Makefile", "pyproject.toml"]:
        assert not PLACEHOLDER.search(read(tmp_path, rel)), rel
        assert "ayintegrity-template" not in read(tmp_path, rel), rel


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-810.2")
def test_default_code_path_is_src_when_present(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "src").mkdir()
    assert cli(capsys, tmp_path, "init", "--prefix", "XX")[0] == 0
    assert 'code_paths = ["src"]' in read(tmp_path, "pyproject.toml")
    assert '  - "src/**"\n' in read(tmp_path, ".claude/rules/traceability.md")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-810.3")
def test_the_claude_md_block_is_inserted_between_markers_and_replaced(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "CLAUDE.md").write_text("# Project\nOwn rules.\n", encoding="utf-8")
    assert cli(capsys, tmp_path, "init", "--prefix", "XX")[0] == 0
    text = read(tmp_path, "CLAUDE.md")
    assert text.startswith("# Project\nOwn rules.\n\n<!-- ayintegrity:begin -->\n")
    assert text.endswith("<!-- ayintegrity:end -->\n")
    (tmp_path / "CLAUDE.md").write_text(text + "\nMore own text.\n", encoding="utf-8")
    config = read(tmp_path, "pyproject.toml").replace('prefix = "XX"', 'prefix = "YY"')
    (tmp_path / "pyproject.toml").write_text(config, encoding="utf-8")
    code, out, err = cli(capsys, tmp_path, "init")
    assert code == 0 and "updated   CLAUDE.md" in out.splitlines()
    assert err == ""  # the block was not edited by hand: replaced without backup
    text = read(tmp_path, "CLAUDE.md")
    assert text.count("<!-- ayintegrity:begin -->") == 1
    assert "`YY-FUN-…`" in text and "`XX-FUN-…`" not in text
    assert text.startswith("# Project\nOwn rules.\n") and text.endswith("\nMore own text.\n")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-820.1")
def test_update_claude_backs_up_local_edits_and_records_versions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli(capsys, tmp_path, "init", "--prefix", "XX")[0] == 0
    manifest = json.loads(read(tmp_path, ".claude/ayintegrity-assets.json"))
    assert manifest["tool_version"]
    entry = manifest["files"][".claude/rules/requirements.md"]
    assert (entry["source"], entry["version"]) == ("claude/rules/requirements.md", 2)
    assert "version: 2 | path: tools/ay-integrity/claude/rules/requirements.md" in read(
        tmp_path, ".claude/rules/requirements.md"
    )
    fresh = read(tmp_path, ".claude/rules/requirements.md")
    edited = fresh + "\nLocal note.\n"
    (tmp_path / ".claude/rules/requirements.md").write_text(edited, encoding="utf-8")
    claude_md = read(tmp_path, "CLAUDE.md").replace("## Requirements", "## Our requirements")
    (tmp_path / "CLAUDE.md").write_text(claude_md, encoding="utf-8")
    (tmp_path / "Makefile").unlink()

    code, out, err = cli(capsys, tmp_path, "init", "--update-claude")
    assert code == 0
    assert out.splitlines() == [
        *[f"unchanged {r}" for r in ASSETS[:3]],
        "updated   .claude/rules/requirements.md",
        "unchanged .claude/rules/traceability.md",
        "updated   CLAUDE.md",
        "unchanged .claude/ayintegrity-assets.json",
    ]  # only the Claude files: the deleted Makefile is not recreated
    assert err.splitlines() == [
        "warning: .claude/rules/requirements.md was edited locally: "
        "saved as .claude/rules/requirements.md.bak",
        "warning: CLAUDE.md: ay-integrity block edited locally: saved as CLAUDE.md.bak",
    ]
    assert read(tmp_path, ".claude/rules/requirements.md") == fresh
    assert read(tmp_path, ".claude/rules/requirements.md.bak") == edited
    assert read(tmp_path, "CLAUDE.md.bak") == claude_md
    assert not (tmp_path / "Makefile").exists()


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-820.1")
def test_an_unedited_older_copy_is_replaced_without_backup(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli(capsys, tmp_path, "init", "--prefix", "XX")[0] == 0
    rel = ".claude/skills/traceable-dev/SKILL.md"
    older = read(tmp_path, rel).replace("# Traceable development", "# Older wording")
    (tmp_path / rel).write_text(older, encoding="utf-8")
    manifest_path = tmp_path / ".claude/ayintegrity-assets.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"][rel]["sha256"] = hashlib.sha256(older.encode()).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")  # as installed earlier
    code, out, err = cli(capsys, tmp_path, "init", "--update-claude")
    assert (code, err) == (0, "")
    assert f"updated   {rel}" in out.splitlines()
    assert "# Traceable development" in read(tmp_path, rel)
    assert not (tmp_path / f"{rel}.bak").exists()


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-810.1")
def test_force_replaces_existing_files_and_keeps_a_backup(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli(capsys, tmp_path, "init", "--prefix", "XX")[0] == 0
    (tmp_path / "requirements/README.md").write_text("mine\n", encoding="utf-8")
    (tmp_path / "requirements/README.md.bak").write_text("older\n", encoding="utf-8")
    code, out, err = cli(capsys, tmp_path, "init", "--force")
    assert code == 0 and "updated   requirements/README.md" in out.splitlines()
    assert "saved as requirements/README.md.bak.1" in err
    assert read(tmp_path, "requirements/README.md.bak.1") == "mine\n"
    assert read(tmp_path, "requirements/README.md").startswith("<!-- version: 1 |")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-810.1")
@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["init"], "--prefix is required"),
        (["init", "--prefix", "xx"], "capital letters and digits"),
        (["init", "--update-claude"], "no pyproject.toml with [tool.ayintegrity]"),
    ],
)
def test_usage_errors_exit_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], args: list[str], message: str
) -> None:
    code, out, err = cli(capsys, tmp_path, *args)
    assert (code, out) == (2, "")
    assert message in err
    assert not (tmp_path / "pyproject.toml").exists()
