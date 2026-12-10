"""
version: 2
path: tools/ay-integrity/tests/unit/test_extract_js.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-210, AYI-FUN-240
Description: static JavaScript extraction — JSDoc `@requirements` on the following
             declaration, exports, class methods; strings, comments, templates and regex
             literals never mistaken for code.
"""

import pytest

from ayintegrity.extractors.js_esm import code_units, mask

SOURCE = """// requirements: XX-FUN-100
import { api } from "./api.js";

/**
 * Load the page.
 * @requirements XX-FUN-110, XX-TEC-100
 */
export async function load() {
  const text = "function fake() { }";
  return api(`/x/${text}`);
}

/** @requirements XX-FUN-110 */
export const render = (node) => {
  return node.innerHTML.replace(/[{}]/g, "");
};

function helper() {
  /* function hidden() {} */
  if (x) { return 1; }
}

const local = function () {};

/**
 * Store.
 * @requirements XX-TEC-100
 */
export class Store {
  /** @requirements XX-FUN-110 */
  get(key) {
    return this.#items[key];
  }

  set(key, value) {
    if (value) {
      this.#items[key] = value;
    }
  }

  #secret() {}

  _internal() {}
}

/** Not exported, no tag. */
function reexported() {}

export { reexported as alias, local };
"""


def _units() -> dict[str, tuple[str, int, bool, list[str], list[str]]]:
    return {
        u.qualname: (u.kind, u.line, u.public, u.refs, u.inherited)
        for u in code_units(SOURCE, "ui/app.js", "@requirements")
    }


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.2")
def test_jsdoc_tag_attaches_to_the_following_declaration() -> None:
    units = _units()
    assert units["load"] == ("function", 8, True, ["XX-FUN-110", "XX-TEC-100"], [])
    assert units["render"] == ("function", 14, True, ["XX-FUN-110"], [])
    assert units["Store"] == ("class", 29, True, ["XX-TEC-100"], [])
    assert units["Store.get"] == ("method", 31, True, ["XX-FUN-110"], ["XX-TEC-100"])
    assert units["reexported"][3] == []


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-240.1", "AYI-FUN-240.2")
def test_exports_and_private_members() -> None:
    units = _units()
    assert units["helper"][2] is False
    assert units["local"][2] is True  # exported through `export { … }`
    assert units["reexported"][2] is True
    assert units["Store.set"][2:] == (True, [], ["XX-TEC-100"])
    assert units["Store.#secret"][2] is False
    assert units["Store._internal"][2] is False


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.2")
def test_strings_comments_and_regex_are_not_code() -> None:
    names = set(_units())
    assert names == {
        "load", "render", "helper", "local", "Store", "Store.get", "Store.set",
        "Store.#secret", "Store._internal", "reexported",
    }  # fmt: skip


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.2")
@pytest.mark.parametrize(
    ("source", "kept"),
    [
        ('a = "x{y}"; // c { }\n', 'a = "    ";         \n'),
        ("a = 'it\\'s {';", "a = '       ';"),
        ("a = b / c; d = e / f;", "a = b / c; d = e / f;"),
        ("x = /[/{]/g;", "x = /    /g;"),
        ("return /}/.test(s);", "return / /.test(s);"),
        ("/* a\n{ */ b", "    \n     b"),
        # substitutions are code; a template nested in one does not end the outer one
        (
            "t = `a${f(`b${'c'}`) ? {x: 1}.x : g}d` + h;",
            "t = `   f(`   ' ' `) ? {x: 1}.x : g  ` + h;",
        ),
        ("t = `<b>${x}</b>`;\nfunction k() {}", "t = `     x     `;\nfunction k() {}"),
    ],
)
def test_mask_keeps_offsets_and_blanks_non_code(source: str, kept: str) -> None:
    assert mask(source) == kept
    assert len(mask(source)) == len(source)
