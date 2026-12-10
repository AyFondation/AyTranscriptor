"""
version: 1
path: tools/ay-integrity/tests/integration/test_contracts_tsc.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-420
Description: `contracts.js` generated from the `api` fixture's OpenAPI document, checked by
             the TypeScript compiler (`tsc --checkJs`): accepted alone and with a correct
             consumer; a
             consumer reading an unknown field or an unchecked nullable one is refused.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests.helpers import FIXTURES

from ayintegrity.contracts.js import render_contracts_js

TSC = shutil.which("tsc")
FLAGS = [
    "--checkJs",
    "--allowJs",
    "--noEmit",
    "--strict",
    "--target",
    "es2022",
    "--module",
    "esnext",
    "--moduleResolution",
    "bundler",
]
GOOD = """\
import { ROUTES } from "./contracts.js";

/** @param {import("./contracts.js").Item} item */
export function label(item) {
  return `${item.name} ${item.price ?? 0} ${ROUTES.createItem.method}`;
}
"""
BAD = """\
/** @param {import("./contracts.js").Item} item */
export function label(item) {
  return `${item.colour} ${item.price.toFixed(2)}`;
}
"""


def tsc(tmp_path: Path, consumer: str | None) -> subprocess.CompletedProcess[str]:
    document = json.loads((FIXTURES / "api/contracts/openapi.json").read_text(encoding="utf-8"))
    module = render_contracts_js(document, "contracts/openapi.json")
    (tmp_path / "contracts.js").write_text(module, encoding="utf-8")
    files = ["contracts.js"]
    if consumer is not None:
        (tmp_path / "consumer.js").write_text(consumer, encoding="utf-8")
        files.append("consumer.js")
    assert TSC is not None
    return subprocess.run(
        [TSC, *FLAGS, *files], cwd=tmp_path, capture_output=True, text=True, check=False
    )


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-420.3")
@pytest.mark.skipif(TSC is None, reason="TypeScript compiler `tsc` not installed")
def test_tsc_accepts_the_generated_module_and_a_correct_consumer(tmp_path: Path) -> None:
    alone = tsc(tmp_path, None)
    assert alone.returncode == 0, alone.stdout
    used = tsc(tmp_path, GOOD)
    assert used.returncode == 0, used.stdout


@pytest.mark.integration
@pytest.mark.req("AYI-FUN-420.3")
@pytest.mark.skipif(TSC is None, reason="TypeScript compiler `tsc` not installed")
def test_tsc_refuses_an_unknown_field_and_an_unchecked_null(tmp_path: Path) -> None:
    result = tsc(tmp_path, BAD)
    assert result.returncode != 0
    assert "'colour' does not exist on type 'Item'" in result.stdout
    assert "'item.price' is possibly 'null' or 'undefined'" in result.stdout
