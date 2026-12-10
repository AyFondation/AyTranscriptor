"""
version: 1
path: tools/ay-integrity/src/ayintegrity/commands/init.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-800, AYI-FUN-810, AYI-FUN-820
Description: `ayintegrity init` — adopt the tool in a project: `[tool.ayintegrity]` section
             (appended, never rewritten), requirements README, Claude skills and rules,
             CLAUDE.md block and Makefile block (between markers, replaced on every run),
             `.gitignore` entry. Existing files are kept unless `--force`.
             `--update-claude` refreshes only the Claude files and the CLAUDE.md block.
             The manifest `.claude/ayintegrity-assets.json` records what was installed
             (tool version, source version, hash): a copy edited since is backed up before
             being replaced. Placeholders `{prefix}`, `{requirements_dir}`, `{code_glob}`,
             `{test_glob}` (one line per path), `{project}` come from the configuration.
"""

import hashlib
import json
import re
import tomllib
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any

from ayintegrity import __version__
from ayintegrity.core.config import Config, load_config
from ayintegrity.resources import asset_dir

MANIFEST = ".claude/ayintegrity-assets.json"
CLAUDE_MD = "CLAUDE.md"
MD_BEGIN, MD_END = "<!-- ayintegrity:begin -->", "<!-- ayintegrity:end -->"
MK_BEGIN, MK_END = "# ayintegrity:begin", "# ayintegrity:end"
TEMPLATE_MARK = "ayintegrity-template:"  # header line of a template, dropped on install
IGNORED = ".ayintegrity/"
_PREFIX = re.compile(r"^[A-Z][A-Z0-9]*$")
_VERSION = re.compile(r"version:\s*(\d+)")
_TARGET = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_.\-/]*)\s*::?(?!=)")
_LISTS = ("code_glob", "test_glob")


class InitError(Exception):
    """Init cannot proceed: missing or invalid option (CLI exit code 2).

    Requirements: AYI-FUN-810
    """


@dataclass
class InitResult:
    """What init did, file by file.

    Requirements: AYI-FUN-810
    """

    lines: list[str] = field(default_factory=list)  # `<action> <path>[ — reason]`
    warnings: list[str] = field(default_factory=list)

    def add(self, action: str, rel: str, reason: str = "") -> None:
        """Record one file outcome (created, updated, unchanged, skipped).

        Requirements: AYI-FUN-810
        """
        self.lines.append(f"{action:<9} {rel}" + (f" — {reason}" if reason else ""))


def fill(text: str, values: dict[str, Any]) -> str:
    """Template text with its header line dropped and placeholders filled; a line holding a
    list placeholder is repeated once per value.

    Requirements: AYI-FUN-810
    """
    lines: list[str] = []
    for line in text.splitlines(keepends=True):
        if TEMPLATE_MARK in line:
            continue
        expanded = [line]
        for name in _LISTS:
            token = "{" + name + "}"
            expanded = [
                e.replace(token, v)
                for e in expanded
                for v in (values[name] if token in e else [""])
            ]
        lines += expanded
    text = "".join(lines).lstrip("\n")
    for name, value in values.items():
        if name not in _LISTS:
            text = text.replace("{" + name + "}", str(value))
    return text


def _glob(root: Path, rel: str) -> str:
    rel = rel.strip("/")
    if rel in ("", "."):
        return "**"
    return rel if (root / rel).is_file() else f"{rel}/**"


def placeholders(config: Config) -> dict[str, Any]:
    """Placeholder values taken from the configuration.

    Requirements: AYI-FUN-810
    """
    pyproject = config.root / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8")) if pyproject.is_file() else {}
    return {
        "prefix": config.prefix,
        "requirements_dir": str(config.trace["requirements_dir"]),
        "project": data.get("project", {}).get("name") or config.root.name,
        "code_glob": [_glob(config.root, p) for p in config.trace["code_paths"]] or ["**"],
        "test_glob": [_glob(config.root, p) for p in config.trace["test_paths"]],
    }


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _backup(path: Path) -> Path:
    target, index = path.with_name(path.name + ".bak"), 1
    while target.exists():
        target, index = path.with_name(f"{path.name}.bak.{index}"), index + 1
    target.write_bytes(path.read_bytes())
    return target


class _Installer:
    def __init__(self, root: Path, force: bool, result: InitResult) -> None:
        self.root, self.force, self.result = root, force, result
        path = root / MANIFEST
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        self.recorded: dict[str, dict[str, Any]] = data.get("files", {})
        self.manifest: dict[str, dict[str, Any]] = {}

    def install(self, rel: str, fresh: str, source: str | None = None) -> None:
        """Write `fresh` at `rel`: created, unchanged, skipped, or replaced (backed up when
        edited since installed). `source`: shipped asset tracked in the manifest."""
        path = self.root / rel
        current = path.read_text(encoding="utf-8") if path.is_file() else None
        if current is not None and current != fresh and not self.force:
            how = "--update-claude" if source else "--force"
            self.result.add("skipped", rel, f"exists, differs (`ayintegrity init {how}`)")
            return
        if source is not None:
            version = _VERSION.search(fresh)
            self.manifest[rel] = {
                "source": source,
                "version": int(version.group(1)) if version else None,
                "sha256": _sha(fresh),
            }
        if current == fresh:
            self.result.add("unchanged", rel)
            return
        if current is not None:
            self._keep_edits(rel, current)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(fresh, encoding="utf-8")
        self.result.add("created" if current is None else "updated", rel)

    def _keep_edits(self, rel: str, current: str) -> None:
        recorded = self.recorded.get(rel, {}).get("sha256")
        if recorded != _sha(current):
            saved = _backup(self.root / rel).relative_to(self.root).as_posix()
            self.result.warnings.append(f"{rel} was edited locally: saved as {saved}")

    def block(self, rel: str, begin: str, end: str, body: str, key: str | None = None) -> None:
        """Insert or replace the marked block of a text file (created if missing)."""
        path = self.root / rel
        fresh_block = f"{begin}\n{body.rstrip()}\n{end}\n"
        current = path.read_text(encoding="utf-8") if path.is_file() else None
        old_block = _marked(current or "", begin, end)
        if key is not None:
            source = "claude/claude-md-section.md"
            self.manifest[key] = {"source": source, "sha256": _sha(fresh_block)}
        if current is None:
            text = fresh_block
        elif old_block is None:
            text = current.rstrip("\n") + "\n\n" + fresh_block
        else:
            text = current.replace(old_block, fresh_block)
            edited = self.recorded.get(key or "", {}).get("sha256") != _sha(old_block)
            if key is not None and old_block != fresh_block and edited:
                saved = _backup(path).relative_to(self.root).as_posix()
                self.result.warnings.append(
                    f"{rel}: ay-integrity block edited locally: saved as {saved}"
                )
        if text == current:
            self.result.add("unchanged", rel)
            return
        path.write_text(text, encoding="utf-8")
        self.result.add("created" if current is None else "updated", rel)

    def save_manifest(self) -> None:
        files = {**self.recorded, **self.manifest}
        text = json.dumps({"tool_version": __version__, "files": files}, indent=2, sort_keys=True)
        path = self.root / MANIFEST
        current = path.read_text(encoding="utf-8") if path.is_file() else None
        if current == text + "\n":
            self.result.add("unchanged", MANIFEST)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
        self.result.add("created" if current is None else "updated", MANIFEST)


def _marked(text: str, begin: str, end: str) -> str | None:
    start = text.find(begin)
    stop = text.find(end, start)
    if start < 0 or stop < 0:
        return None
    stop += len(end)
    return text[start : stop + 1 if text[stop : stop + 1] == "\n" else stop]


def _walk(folder: Traversable, prefix: str = "") -> Iterator[tuple[str, Traversable]]:
    for item in sorted(folder.iterdir(), key=lambda t: t.name):
        if item.is_dir():
            yield from _walk(item, f"{prefix}{item.name}/")
        elif not item.name.startswith("."):
            yield f"{prefix}{item.name}", item


def claude_assets() -> Iterator[tuple[str, str, str]]:
    """(installed path, source path, text) of every shipped skill and rule.

    Requirements: AYI-FUN-810, AYI-FUN-820
    """
    claude = asset_dir("claude")
    for group in ("skills", "rules"):
        for rel, item in _walk(claude.joinpath(group)):
            yield f".claude/{group}/{rel}", f"claude/{group}/{rel}", item.read_text("utf-8")


def _template(name: str) -> str:
    return asset_dir("templates").joinpath(name).read_text(encoding="utf-8")


def _default_code_paths(root: Path) -> list[str]:
    return next(([d] for d in ("src", "app") if (root / d).is_dir()), ["."])


def _pyproject(
    root: Path, prefix: str | None, code_paths: Sequence[str], result: InitResult
) -> None:
    path = root / "pyproject.toml"
    current = path.read_text(encoding="utf-8") if path.is_file() else None
    if current is not None and "ayintegrity" in tomllib.loads(current).get("tool", {}):
        result.add("skipped", "pyproject.toml", "[tool.ayintegrity] already configured")
        return
    if prefix is None:
        raise InitError("--prefix is required: no [tool.ayintegrity] section yet")
    if not _PREFIX.match(prefix):
        raise InitError(f"--prefix {prefix!r}: capital letters and digits, starting with a letter")
    section = fill(
        _template("pyproject-section.toml"),
        {
            "prefix": prefix,
            "code_paths": json.dumps(list(code_paths) or _default_code_paths(root)),
            "test_paths": json.dumps(["tests"]),
            "code_glob": [],
            "test_glob": [],
        },
    )
    if current is None:
        path.write_text(section, encoding="utf-8")
        result.add("created", "pyproject.toml")
    else:
        path.write_text(current.rstrip("\n") + "\n\n" + section, encoding="utf-8")
        result.add("updated", "pyproject.toml", "[tool.ayintegrity] added")


def _makefile(installer: _Installer) -> None:
    path = installer.root / "Makefile"
    current = path.read_text(encoding="utf-8") if path.is_file() else ""
    block = _marked(current, MK_BEGIN, MK_END)
    outside = current.replace(block, "") if block else current
    defined = {m.group(1) for line in outside.splitlines() if (m := _TARGET.match(line))}
    chunks, names = [], []
    for chunk in fill(_template("Makefile.mk"), {}).strip().split("\n\n"):
        name = chunk.split(":", 1)[0].strip()
        if name in defined:
            installer.result.add("skipped", f"Makefile:{name}", "target already defined")
        else:
            chunks.append(chunk)
            names.append(name)
    body = "\n\n".join([f".PHONY: {' '.join(names)}", *chunks])
    installer.block("Makefile", MK_BEGIN, MK_END, body)


def _gitignore(root: Path, result: InitResult) -> None:
    path = root / ".gitignore"
    current = path.read_text(encoding="utf-8") if path.is_file() else None
    entries = {line.split("#")[0].strip().strip("/") for line in (current or "").splitlines()}
    if IGNORED.strip("/") in entries:
        result.add("unchanged", ".gitignore")
        return
    line = f"{IGNORED}   # ay-integrity test run and report (generated)\n"
    path.write_text((current.rstrip("\n") + "\n" if current else "") + line, encoding="utf-8")
    result.add("created" if current is None else "updated", ".gitignore")


def run_init(
    root: Path,
    *,
    prefix: str | None = None,
    code_paths: Sequence[str] = (),
    force: bool = False,
    update_claude: bool = False,
) -> InitResult:
    """Adopt ay-integrity in the project at `root`, or refresh its Claude files.

    Requirements: AYI-FUN-800, AYI-FUN-810, AYI-FUN-820
    """
    root = root.resolve()
    result = InitResult()
    if not update_claude:
        _pyproject(root, prefix, code_paths, result)
    config = load_config(root)
    values = placeholders(config)
    installer = _Installer(config.root, force or update_claude, result)
    for rel, source, text in claude_assets():
        installer.install(rel, fill(text, values), source)
    section = fill(asset_dir("claude").joinpath("claude-md-section.md").read_text("utf-8"), values)
    installer.block(CLAUDE_MD, MD_BEGIN, MD_END, section, key=CLAUDE_MD)
    if not update_claude:
        readme = fill(_template("requirements-README.md"), values)
        installer.install(f"{values['requirements_dir']}/README.md", readme)
        _makefile(installer)
        _gitignore(config.root, result)
    installer.save_manifest()
    return result
