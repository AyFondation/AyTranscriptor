"""
version: 1
path: tools/ay-integrity/src/ayintegrity/architecture/layers.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-700, AYI-TEC-410
Description: R020 — one import-linter `layers` contract per `[tool.ayintegrity.layers]` entry
             (container → layers, highest first; `a : b` siblings may import each other,
             `a | b` siblings may not), checked in a subprocess of this interpreter so the
             project's packages never enter this process. No import-linter configuration is
             needed in the project. Each violation is reported at the importer's first import
             line of the chain, naming the imported module.
"""

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from ayintegrity.core.config import Config
from ayintegrity.core.extras import require
from ayintegrity.core.findings import Finding
from ayintegrity.core.rules import finding

# Run by this interpreter with the project's package directories on PYTHONPATH.
CHECKER = r"""
import json, sys
from importlinter.application.use_cases import create_report
from importlinter.application.user_options import UserOptions
from importlinter.configuration import configure
from importlinter.contracts.layers import LayersContract
from importlinter.domain.contract import registry

configure()
registry.register(LayersContract, "layers")
spec = json.loads(sys.argv[1])
contracts = [
    {"name": c, "id": f"layers-{i}", "type": "layers", "containers": [c], "layers": layers}
    for i, (c, layers) in enumerate(spec["layers"].items())
]
options = UserOptions({"root_packages": spec["roots"]}, contracts)
report = create_report(options, cache_dir=None)
violations = []
for contract, check in report.get_contracts_and_checks():
    for dependency in check.metadata.get("invalid_dependencies", []):
        for route in dependency["routes"]:
            violations.append({
                "container": contract.name,
                "chain": [
                    [link["importer"], link["imported"], sorted(link["line_numbers"] or [0])]
                    for link in route["chain"]
                ],
            })
json.dump(violations, sys.stdout)
"""


class LayersError(Exception):
    """The layer check could not run (package not found, import-linter failure).

    Requirements: AYI-FUN-700
    """


@dataclass(frozen=True, order=True)
class Violation:
    """An import chain going up the layer order, from its first importer.

    Requirements: AYI-FUN-700
    """

    container: str
    chain: tuple[tuple[str, str, int], ...]  # (importer, imported, line) per link


def package_dirs(config: Config) -> dict[str, Path]:
    """Directory holding each top-level package named in the layers: the project root, a
    code path or a code path's parent.

    Requirements: AYI-FUN-700
    """
    candidates = [config.root]
    for rel in config.trace["code_paths"]:
        path = config.root / rel
        candidates += [path, path.parent]
    found: dict[str, Path] = {}
    for container in config.layers:
        top = container.split(".")[0]
        where = next((d for d in candidates if (d / top / "__init__.py").is_file()), None)
        if where is None:
            raise LayersError(
                f"tool.ayintegrity.layers: package {top!r} not found at the project root "
                "or in trace.code_paths"
            )
        found[top] = where
    return found


def find_violations(config: Config) -> list[Violation]:
    """Layer violations of every declared container.

    Requirements: AYI-FUN-700, AYI-TEC-410
    """
    require("importlinter", "layers", "the layer check (R020)")
    dirs = package_dirs(config)
    env = dict(os.environ)
    paths = sorted({str(d) for d in dirs.values()})
    env["PYTHONPATH"] = os.pathsep.join([*paths, *filter(None, [env.get("PYTHONPATH")])])
    spec = {"roots": sorted(dirs), "layers": config.layers}
    result = subprocess.run(
        [sys.executable, "-c", CHECKER, json.dumps(spec)],
        cwd=config.root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        last = (result.stderr.strip().splitlines() or ["no output"])[-1]
        raise LayersError(f"layer check failed: {last}")
    return sorted(
        Violation(v["container"], tuple((a, b, lines[0]) for a, b, lines in v["chain"]))
        for v in json.loads(result.stdout)
    )


def _module_path(dirs: dict[str, Path], root: Path, module: str) -> str:
    base = dirs[module.split(".")[0]] / module.replace(".", "/")
    path = base.with_suffix(".py") if base.with_suffix(".py").is_file() else base / "__init__.py"
    return path.relative_to(root).as_posix()


def check_layers(config: Config) -> list[Finding]:
    """R020 findings: one per violating import chain, at the importer's line.

    Requirements: AYI-FUN-700
    """
    if not config.layers:
        return []
    dirs = package_dirs(config)
    findings = []
    for violation in find_violations(config):
        importer, imported, line = violation.chain[0]
        target = violation.chain[-1][1]
        message = f"{importer} imports {imported}"
        if len(violation.chain) > 1:
            via = " → ".join([importer, *(link[1] for link in violation.chain)])
            message = f"{importer} reaches {target} through {via}"
        message += f", against the layer order of {violation.container!r}"
        findings.append(finding("R020", _module_path(dirs, config.root, importer), line, message))
    return findings
