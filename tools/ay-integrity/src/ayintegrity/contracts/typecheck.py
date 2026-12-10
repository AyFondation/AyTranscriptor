"""
version: 1
path: tools/ay-integrity/src/ayintegrity/contracts/typecheck.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-450
Description: the UI type check (R010) — the TypeScript compiler `tsc` run as a checker only on
             the `.js` / `.mjs` files of every component with `typecheck_js = true`. The
             compiler configuration is generated in a temporary directory (the project needs
             no `tsconfig.json` and nothing is written in it): plain JavaScript checked with
             JSDoc types (`checkJs`), `strict` (unknown fields, missing required fields, wrong
             types, unchecked `null`, parameters without type), browser library, no emit.
             A missing or failing compiler is a setup error (exit 2), never a crash.
"""

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from ayintegrity.core.config import Config
from ayintegrity.core.findings import Finding
from ayintegrity.core.rules import finding

COMPILER_OPTIONS: dict[str, object] = {
    "allowJs": True,
    "checkJs": True,
    "noEmit": True,
    "strict": True,
    "target": "es2022",
    "module": "esnext",
    "moduleResolution": "bundler",
    "lib": ["es2022", "dom", "dom.iterable"],
    "types": [],
    "skipLibCheck": True,
    "noErrorTruncation": True,
    "pretty": False,
}
_DIAGNOSTIC = re.compile(
    r"^(?P<file>.+?)\((?P<line>\d+),(?P<col>\d+)\): error (?P<code>TS\d+): (?P<message>.*)$"
)
_INSTALL = "install Node.js and the TypeScript compiler: npm install -g typescript"


class TypeCheckError(Exception):
    """The TypeScript compiler is missing or could not check the UI (CLI exit code 2).

    Requirements: AYI-FUN-450
    """


def typecheck_configured(config: Config) -> bool:
    """At least one component asks for the UI type check.

    Requirements: AYI-FUN-450
    """
    return any(component["typecheck_js"] for component in config.components.values())


def compiler_config(config: Config) -> dict[str, object]:
    """The generated `tsconfig.json`: options and the JavaScript files of the checked
    components (absolute paths, so the file may live outside the project).

    Requirements: AYI-FUN-450
    """
    include: list[str] = []
    for component in config.components.values():
        if not component["typecheck_js"]:
            continue
        for rel in component["paths"]:
            path = (config.root / rel).resolve()
            if path.suffix in (".js", ".mjs"):
                include.append(path.as_posix())
            else:
                include += [f"{path.as_posix()}/**/*.js", f"{path.as_posix()}/**/*.mjs"]
    return {"compilerOptions": COMPILER_OPTIONS, "include": include}


def check_types(config: Config) -> list[Finding]:
    """R010 findings, one per compiler error, sorted by file and line.

    Requirements: AYI-FUN-450
    """
    tsc = shutil.which("tsc")
    if tsc is None:
        raise TypeCheckError(f"the UI type check (R010) needs `tsc`: {_INSTALL}")
    with tempfile.TemporaryDirectory(prefix="ayintegrity-tsc-") as tmp:
        tsconfig = Path(tmp) / "tsconfig.json"
        tsconfig.write_text(json.dumps(compiler_config(config), indent=2), encoding="utf-8")
        try:
            run = subprocess.run(
                [tsc, "-p", str(tsconfig)],
                cwd=config.root,
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as exc:
            raise TypeCheckError(
                f"the TypeScript compiler could not run ({exc}): {_INSTALL}"
            ) from exc
    findings = parse_output(config.root, run.stdout)
    if run.returncode != 0 and not findings:
        output = (run.stdout + run.stderr).strip() or f"exit code {run.returncode}"
        raise TypeCheckError(f"the TypeScript compiler failed: {output}")
    return findings


def parse_output(root: Path, output: str) -> list[Finding]:
    """Compiler diagnostics as R010 findings; indented continuation lines are appended to the
    message of the diagnostic they follow.

    Requirements: AYI-FUN-450
    """
    found: list[tuple[str, int, str]] = []
    for raw in output.splitlines():
        match = _DIAGNOSTIC.match(raw)
        if match is not None:
            found.append(
                (
                    _relative(root, match["file"]),
                    int(match["line"]),
                    f"{match['message']} ({match['code']})",
                )
            )
        elif raw.startswith(" ") and raw.strip() and found:
            path, line, message = found[-1]
            found[-1] = (path, line, f"{message} {raw.strip()}")
    return [finding("R010", path, line, message) for path, line, message in sorted(found)]


def _relative(root: Path, name: str) -> str:
    path = (root / name).resolve()
    try:
        return path.relative_to(root.resolve()).as_posix()
    except ValueError:
        return name.replace("\\", "/")
