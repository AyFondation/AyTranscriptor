"""
version: 1
path: tools/ay-integrity/tests/unit/test_js_graph.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-530
Description: the `js-esm` extractor with tree-sitter — event handlers named after element and
             event, calls resolved within and across modules (named, aliased, namespace and
             default imports, `this.method`), browser and library calls left out.
"""

import pytest

from ayintegrity.extractors.base import ExtractOptions
from ayintegrity.extractors.js_esm import JsEsmExtractor

pytest.importorskip("tree_sitter_javascript")

APP = """import {save, load as fetchAll} from "./api.js";
import * as view from "../ui/view.js";
import main from "./main.js";
import {format} from "some-library";

export function start(button) {
  button.addEventListener("click", () => save());
  document.getElementById("refresh").addEventListener("click", refresh);
  document.querySelector(".items li").addEventListener("dblclick", (e) => view.edit(e));
  window.onload = () => { main(); };
  button.addEventListener("click", function () { format(1); console.log("again"); });
}

async function refresh() {
  view.render(await fetchAll());
}

class Panel {
  open() {
    this.close();
    this.button.onclick = () => this.close();
  }
  close() {}
}
"""
API = """export async function save() { return 1; }
async function loadAll() { return []; }
export {loadAll as load};
"""
VIEW = """export function render(items) { return helper(items); }
export const edit = (event) => event;
function helper(items) { return items.length; }
"""
MAIN = """export default function main() { return 0; }
"""


def _extract() -> tuple[set[str], set[tuple[str, str]]]:
    sources = {
        "web/app.js": APP,
        "web/api.js": API,
        "ui/view.js": VIEW,
        "web/main.js": MAIN,
    }
    extraction = JsEsmExtractor().extract(sources, ExtractOptions())
    handlers = {n.id for n in extraction.nodes if n.kind == "ui_handler"}
    calls = {(e.source, e.target) for e in extraction.edges if e.kind == "calls"}
    return handlers, calls


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-530.1")
def test_event_handlers_are_named_after_element_and_event() -> None:
    handlers, calls = _extract()
    assert handlers == {
        "ui_handler:web/app.js::button.click",
        "ui_handler:web/app.js::button.click#2",
        "ui_handler:web/app.js::#refresh.click",
        "ui_handler:web/app.js::.items li.dblclick",
        "ui_handler:web/app.js::window.load",
        "ui_handler:web/app.js::this.button.click",
    }
    # A handler's own calls belong to it, not to the function registering it.
    assert ("ui_handler:web/app.js::button.click", "function:web/api.js::save") in calls
    assert ("function:web/app.js::start", "function:web/api.js::save") not in calls
    # A handler given by name calls that function.
    assert ("ui_handler:web/app.js::#refresh.click", "function:web/app.js::refresh") in calls


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-530.2")
def test_calls_to_imported_functions_are_resolved_across_modules() -> None:
    _handlers, calls = _extract()
    assert calls == {
        ("ui_handler:web/app.js::button.click", "function:web/api.js::save"),
        ("ui_handler:web/app.js::#refresh.click", "function:web/app.js::refresh"),
        ("ui_handler:web/app.js::.items li.dblclick", "function:ui/view.js::edit"),
        ("ui_handler:web/app.js::window.load", "function:web/main.js::main"),
        ("function:web/app.js::refresh", "function:ui/view.js::render"),
        ("function:web/app.js::refresh", "function:web/api.js::loadAll"),  # `export {… as}`
        ("function:ui/view.js::render", "function:ui/view.js::helper"),
        ("function:web/app.js::Panel.open", "function:web/app.js::Panel.close"),
        ("ui_handler:web/app.js::this.button.click", "function:web/app.js::Panel.close"),
    }  # `format` (package import), `console.log`, `document.…`: not project functions
