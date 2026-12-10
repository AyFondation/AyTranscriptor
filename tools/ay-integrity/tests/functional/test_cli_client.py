"""
version: 2
path: tools/ay-integrity/tests/functional/test_cli_client.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-440
Description: `ayintegrity check` API client gate (R001-R004) on the `api` fixture — clean UI
             silent; defects injected in a copy: unknown client function, HTTP calls outside
             the client, requests differing from their operation (method, path, path
             parameters, query, body, route of another operation), operations without client
             function; missing client module; URL builders checked as GET; every unchecked
             access to the API in the client reported (no request, computed URL outside the
             shared helper, XMLHttpRequest, stray `/api/` literal).
"""

from pathlib import Path

import pytest
from tests.helpers import inject, write

from ayintegrity.cli import main

pytest.importorskip("tree_sitter_javascript")

CLIENT = "ui/api.js"
ALLOW = 'allow_unused_operations = ["GET /api/health"]\n'
FUNCTIONS = {  # client function → text of its request in the fixture
    "get_item_api_items__item_id__get": "/api/items/${",
    "list_items_api_items_get": "ROUTES.list_items_api_items_get",
    "createItem": "ROUTES.createItem",
}


def check(capsys: pytest.CaptureFixture[str], root: Path) -> tuple[int, list[str], str]:
    code = main(["--root", str(root), "check"])
    out, err = capsys.readouterr()
    return code, [line for line in out.splitlines() if line[:2] == "R0"], err


def line_of(root: Path, rel: str, text: str) -> int:
    lines = (root / rel).read_text(encoding="utf-8").splitlines()
    return next(i for i, line in enumerate(lines, 1) if text in line)


@pytest.mark.functional
@pytest.mark.req(
    "AYI-FUN-440.1", "AYI-FUN-440.2", "AYI-FUN-440.3", "AYI-FUN-440.4", "AYI-FUN-440.5"
)
def test_a_client_following_the_contract_passes(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert check(capsys, api_project) == (0, [], "0 error(s), 0 warning(s)\n")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-440.1")
def test_client_function_without_operation(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inject(
        api_project,
        CLIENT,
        "/**\n * @requirements XX-FUN-110\n",
        "export const deleteItem = (id) => id;\n\n/**\n * @requirements XX-FUN-110\n",
    )
    code, findings, _err = check(capsys, api_project)
    line = line_of(api_project, CLIENT, "deleteItem")
    assert (code, findings) == (
        1,
        [
            f"R001 error {CLIENT}:{line} client function `deleteItem` matches no operationId "
            "of contracts/openapi.json"
        ],
    )


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-440.2")
def test_http_calls_outside_the_client(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(
        api_project,
        "ui/rogue.js",
        "export async function peek() {\n"
        '  const r = await fetch("/api/items");\n'
        "  const source = new EventSource(`/api/items/${1}`);\n"
        "  return new XMLHttpRequest();\n"
        "}\n"
        'const note = "see /api/ docs";  // not an API path: does not start with it\n',
    )
    code, findings, _err = check(capsys, api_project)
    assert code == 1
    assert findings == [
        'R002 error ui/rogue.js:2 API path "/api/items" outside the API client ui/api.js',
        "R002 error ui/rogue.js:2 `fetch` call outside the API client ui/api.js",
        "R002 error ui/rogue.js:3 API path `/api/items/${1}` outside the API client ui/api.js",
        "R002 error ui/rogue.js:3 `EventSource` outside the API client ui/api.js",
        "R002 error ui/rogue.js:4 `XMLHttpRequest` outside the API client ui/api.js",
    ]


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-440.3", "AYI-FUN-440.5")
@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (
            "/api/items/${encodeURIComponent(itemId)}?verbose=${verbose}`);",
            '/api/items/${encodeURIComponent(itemId)}?verbose=${verbose}`, {method: "DELETE"});',
            "uses DELETE, the operation is GET /api/items/{item_id}",
        ),
        (
            "`/api/items/${",
            "`/api/item/${",
            "path /api/item/{…} does not match /api/items/{item_id}",
        ),
        (
            "/api/items/${encodeURIComponent(itemId)}",
            "/api/items/${encodeURIComponent(name)}",
            "path parameters (name) differ from (item_id)",
        ),
        (
            "/api/items/${encodeURIComponent(itemId)}?verbose=${verbose}",
            "/api/items/${encodeURIComponent(itemId)}?verbose=${verbose}&full=1",
            "unknown query parameter `full` (expected one of: verbose)",
        ),
        (
            "call(ROUTES.list_items_api_items_get)",
            "call(ROUTES.list_items_api_items_get, {path: {id: 1}})",
            "path parameters (id) differ from ()",
        ),
        (
            "call(ROUTES.list_items_api_items_get)",
            "call(ROUTES.list_items_api_items_get, {body: {}})",
            "sends a body, the operation GET /api/items takes none",
        ),
        (
            "call(ROUTES.createItem, {body: item})",
            "call(ROUTES.createItem, {query: {}})",
            "sends no body, the operation POST /api/items requires one",
        ),
        (
            "call(ROUTES.list_items_api_items_get)",
            'call(ROUTES["createItem"], {body: {}})',
            "uses the route of `createItem`, not its own operation (GET /api/items)",
        ),
    ],
)
def test_request_differing_from_its_operation(
    api_project: Path, capsys: pytest.CaptureFixture[str], old: str, new: str, message: str
) -> None:
    function = next(f for f in FUNCTIONS if FUNCTIONS[f] in old)
    inject(api_project, CLIENT, old, new)
    code, findings, _err = check(capsys, api_project)
    line = line_of(api_project, CLIENT, new)
    assert (code, findings) == (1, [f"R003 error {CLIENT}:{line} `{function}`: {message}"])


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-440.4")
def test_operation_without_client_function_is_a_warning_unless_allowed(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inject(api_project, "pyproject.toml", ALLOW, "")
    code, findings, _err = check(capsys, api_project)
    assert (code, findings) == (
        0,
        [
            "R004 warning contracts/openapi.json:1 operation `health_api_health_get` "
            "(GET /api/health) has no client function in ui/api.js"
        ],
    )


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-440.1")
def test_missing_client_module_is_a_setup_error(
    api_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (api_project / CLIENT).unlink()
    code, findings, err = check(capsys, api_project)
    assert (code, findings) == (2, [])
    assert err == "error: tool.ayintegrity.contracts.api_client: ui/api.js not found\n"


def append(root: Path, text: str) -> None:
    path = root / CLIENT
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-440.6")
@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ('"/api/health"', []),
        ('"/api/healthz"', ["path /api/healthz does not match /api/health"]),
        ("`/api/health?full=${1}`", ["unknown query parameter `full`"]),
    ],
)
def test_url_builder_is_checked_as_a_get_of_its_operation(
    api_project: Path, capsys: pytest.CaptureFixture[str], url: str, expected: list[str]
) -> None:
    append(api_project, f"\nexport function health_api_health_get() {{\n  return {url};\n}}\n")
    code, findings, _err = check(capsys, api_project)
    line = line_of(api_project, CLIENT, "  return " + url)
    assert (code, findings) == (
        1 if expected else 0,
        [f"R003 error {CLIENT}:{line} `health_api_health_get`: {m}" for m in expected],
    )


COMPUTED = (
    "`fetch` call with a computed URL outside the shared helper (a non-exported function every "
    "call of which passes a route)"
)


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-440.7")
@pytest.mark.parametrize(
    ("code_text", "marker", "message"),
    [
        (
            "export function health_api_health_get() {\n  return 1;\n}\n",
            "export function health_api_health_get",
            "`health_api_health_get`: makes no request and returns no API URL",
        ),
        (
            "export function health_api_health_get() {\n  const u = location.href;\n"
            "  return fetch(u);\n}\n",
            "return fetch(u)",
            COMPUTED,
        ),
        (
            "export function health_api_health_get() {\n  call(ROUTES.health_api_health_get);\n"
            '  return call({method: "GET", path: location.href});\n}\n',
            "const response = await fetch(",
            COMPUTED,
        ),
        (
            "function legacy() {\n  return new XMLHttpRequest();\n}\n",
            "new XMLHttpRequest()",
            "`XMLHttpRequest` cannot be checked: use `fetch`",
        ),
        (
            'const BASE = "/api/items";\n',
            "const BASE",
            'API path "/api/items" is not checked: not a request or URL of an exported client '
            "function",
        ),
        (
            'function peek() {\n  return fetch("/api/items");\n}\n',
            'return fetch("/api/items")',
            "`fetch` call is not checked: not a request or URL of an exported client function",
        ),
    ],
)
def test_every_unchecked_access_to_the_api_in_the_client_is_reported(
    api_project: Path,
    capsys: pytest.CaptureFixture[str],
    code_text: str,
    marker: str,
    message: str,
) -> None:
    append(api_project, "\n" + code_text)
    code, findings, _err = check(capsys, api_project)
    line = line_of(api_project, CLIENT, marker)
    assert (code, findings) == (1, [f"R003 error {CLIENT}:{line} {message}"])
