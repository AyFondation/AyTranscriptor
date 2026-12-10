"""
version: 2
path: tools/ay-integrity/tests/unit/test_jscoverage.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-330
Description: JavaScript coverage mapping without a browser — script URL to UI file, V8 block
             ranges to code lines (nested blocks override, comments and blank lines are not
             code, UTF-16 offsets), function body lines of the `js-esm` extractor.
"""

from pathlib import Path

import pytest

from ayintegrity.core.jscoverage import script_file, script_lines
from ayintegrity.extractors.js_esm import code_units

FILES = {"app/ui/js/app.js", "app/ui/js/view.js", "app/ui/lib/view.js"}


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-330.2")
@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("http://127.0.0.1:8000/js/app.js?v=2", "app/ui/js/app.js"),
        ("https://host/ui/js/app.js", "app/ui/js/app.js"),
        ("http://host/view.js", None),  # two UI files end with it: not attributed
        ("http://host/js/view.js", "app/ui/js/view.js"),
        ("http://host/vendor/lib.js", None),  # not a UI file
        ("http://host/index.html", None),
        ("chrome-extension://x/app.js", None),
    ],
)
def test_scripts_are_attributed_to_ui_files_by_url(url: str, expected: str | None) -> None:
    assert script_file(url, Path("/project"), FILES) == expected


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-330.2")
def test_file_urls_name_the_file_itself(tmp_path: Path) -> None:
    root = tmp_path / "project"
    assert script_file(f"file://{root}/app/ui/js/app.js", root, FILES) == "app/ui/js/app.js"
    assert script_file(f"file://{root}/other/app.js", root, FILES) is None
    assert script_file(f"file://{tmp_path}/elsewhere.js", root, FILES) is None


SOURCE = """// comment line
const label = "😀";
function shown(x) {
  if (x) {
    return 1;
  }

  return 2;
}
"""


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-330.2", "AYI-FUN-330.3")
def test_block_ranges_become_code_lines() -> None:
    whole = len(SOURCE.encode("utf-16-le")) // 2  # V8 offsets count UTF-16 units
    function = SOURCE.index("function") + 1  # one emoji before: +1 UTF-16 unit
    block = SOURCE.index("{\n    return 1") + 1
    lines = script_lines(
        SOURCE,
        [
            {"ranges": [{"startOffset": 0, "endOffset": whole, "count": 1}]},
            {
                "ranges": [
                    {"startOffset": function, "endOffset": whole - 1, "count": 1},
                    {"startOffset": block, "endOffset": block + 21, "count": 0},
                ]
            },
        ],
    )
    assert sorted(lines.code) == [2, 3, 4, 5, 6, 8, 9]  # comment and blank lines are not code
    assert sorted(lines.covered) == [2, 3, 4, 8, 9]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-330.3")
def test_function_bodies_are_known_to_link_lines_to_functions() -> None:
    text = """export function call(route, {path = {}} = {}) {
  return route;
}
export const one = (x) => x + 1;
export const two = async ({a = {}}) => {

  return a;
};
export class K {
  m(p = {}) { return p; }
}
"""
    bodies = {u.qualname: u.body for u in code_units(text, "a.js", "@requirements")}
    assert bodies == {"call": (2, 3), "one": (4, 4), "two": (7, 8), "K": None, "K.m": (10, 10)}
