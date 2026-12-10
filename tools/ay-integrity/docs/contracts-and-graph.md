<!-- version: 8 | path: tools/ay-integrity/docs/contracts-and-graph.md | project: AyFondation/ay-integrity -->
# Contracts and workflow graph

## 1. Contracts: one pivot, generated outputs

The server models (e.g. pydantic) are the only description of data shapes. From them:

| Artifact | Produced by | Committed | Used for |
|---|---|---|---|
| `openapi.json` | the web framework (FastAPI) via `ayintegrity contracts` | yes | pivot contract, diff in review |
| `contracts.js` | generator: OpenAPI → ES module with route constants + JSDoc `@typedef` | yes | UI types, editor completion, `tsc` |

`ayintegrity check` fails (`R011`) when a committed artifact differs from a fresh generation:
change the models, regenerate, commit both.

Any backend that produces OpenAPI is supported: set `openapi_file` alone and the tool reads the
project's document (it generates `contracts.js` only). With `openapi_app` (`module:attribute`,
an application factory or object), `ayintegrity contracts` loads the application in a
subprocess of the project's interpreter, from the project root — the only run of project code
besides the test run; the factory must only build the application (no network, no I/O beyond
its settings). The same run records the routes (method, path, operationId, handler, request
and response models) in `.ayintegrity/routes.json` (not committed) for the `fastapi` extractor.
`openapi.json` is written with sorted keys and 2-space indentation; both files are rewritten
only when their content changes. `contracts --check` (also run by `ayintegrity check`) never
writes `openapi.json` or `contracts.js`; with `openapi_app` it still refreshes the route record
`.ayintegrity/routes.json`, a local cache: keep `.ayintegrity/` out of version control.

## 2. Single API client in the UI

All HTTP calls of the UI go through **one module** (configured, e.g. `app/ui/js/api.js`) with
**one exported function per operation**, named after the OpenAPI `operationId`:

```js
import {ROUTES} from './contracts.js';
/** @requirements TR-FUN-550
 *  @param {string} jobId
 *  @param {Transcript} transcript
 *  @returns {Promise<SaveResult>} */
export async function saveTranscript(jobId, transcript) { … }
```

Checks:

| Rule | Check |
|---|---|
| `R001` | every client function maps to an existing operation |
| `R002` | no HTTP call (`fetch`, `EventSource`, `XMLHttpRequest`, `/api/` string) outside the client |
| `R003` | method, path parameters, query parameters and body match the operation; every other access to the API in the client is reported |
| `R004` | operations without client function are listed (warning; allow-list for external APIs) |
| `R010` | `tsc --checkJs --noEmit` on the UI: field names, required fields, types, `null` handling |
| `R030` | at runtime, during functional tests, every request and response matches the contract |

How the client is read (R001–R004 need the `js` extra; missing: exit 2):

- **Client functions** are the functions exported by the client module; each is named after an
  `operationId` (R001). Other exports (constants) and private helpers are not checked.
- **Requests** must be statically readable, in one of two forms:
  - route form: any call passing `ROUTES.<operationId>` (or `ROUTES["…"]`) then an options
    object `{path: {…}, query: {…}, body}`: the method comes from the contract; the keys of
    `path` and `query` are compared with the operation's parameters, `body` with its request
    body;
  - literal form: `fetch(URL, {method, body})` or `new EventSource(URL)` with a string or
    template literal URL: `${…}` path segments are path parameters (named after the
    variable or property inside), `?key=` pairs are query parameters; the method defaults to
    `GET`.

- **URL builders**: a client function returning a string or template literal starting with
  `/api/` (for an element that loads the URL itself: `<audio src>`, a download link) is checked
  as a `GET` request of its operation.
- **Every access to the API in the client is checked** (R003): a client function with no
  access at all; a `fetch` / `EventSource` whose URL is computed, except in the **shared
  helper** — a non-exported function every call of which passes a route as first argument
  (e.g. `call(ROUTES.x, …)`); any `XMLHttpRequest`; any `/api/` literal (or literal-URL call)
  outside the requests and URLs of exported client functions.
- Path parameter names are compared without case and underscores (`itemId` = `item_id`);
  query parameters exactly, since they are sent as written.
- **R002** scans every `.js` / `.mjs` file of `trace.code_paths` except the client and the
  generated `js_contracts`: `fetch(…)` (also `window.fetch`), `new EventSource(…)`,
  `XMLHttpRequest`, and strings or templates starting with `/api/`.
- **R004** allow-list entries are `METHOD /path`, as in the OpenAPI document.

`R010` uses the TypeScript compiler as a checker only: the UI stays plain JavaScript, no build
step. It is optional per component (`typecheck_js`); projects without a JS UI skip it. The tool
generates the compiler configuration in a temporary directory (nothing is written in the
project, no `tsconfig.json` to maintain): `checkJs`, `strict`, `noEmit`, ES2022 modules,
browser library. `strict` means every function parameter needs a JSDoc type (`@param`) and
every possibly `null` value (e.g. `document.getElementById`) a check before use. A missing
`tsc`, or one that cannot run (Node.js missing), stops `check` with exit code 2.

## 3. Architecture layers

Allowed dependency direction is declared once (`[tool.ayintegrity.layers]`) and checked with
import-linter (`R020`). Typical server stack: `api → services → pipeline → adapters → models`
(a layer may import the layers to its right, never to its left).

```toml
[tool.ayintegrity.layers]
"app.server" = ["api", "services : pipeline", "adapters | storage", "models"]
```

- `"services : pipeline"`: siblings on one level, free to import each other;
  `"adapters | storage"`: independent siblings, importing neither way.
- `ayintegrity check` turns each entry into an import-linter `layers` contract (no import-linter
  configuration in the project) and runs it in a subprocess of the same interpreter, with the
  package's directory on `PYTHONPATH`; project code is parsed, never imported.
- Each forbidden import chain gives one `R020` at the first import line of the importer, naming
  the imported module, and the whole chain when the import is indirect.

## 4. The graph

### Model (technology-neutral, JSON schema versioned)

| Node kind | Example |
|---|---|
| `requirement` | `TR-FUN-480` |
| `module` / `class` | `app.server.services.transcripts`, `…transcripts.Store` |
| `file` | `app/ui/index.html` (a non-code file whose header references requirements) |
| `external` | `json.dumps` (a call by name that is not resolved within the project) |
| `ui_handler` | `onPickSpeaker` (event handler in a UI module) |
| `client_call` | `api.saveTranscript` |
| `http_route` | `PUT /api/jobs/{id}/transcript` |
| `function` | `services.transcripts.save` (methods: `…Store.save`), with its signature |
| `model` / `attribute` | `Transcript`, `Word.spk` |
| `test` | `tests/ui/test_speakers.py::test_reassign_part` |

| Edge kind | Meaning |
|---|---|
| `calls` | function / handler calls another (static analysis) |
| `requests` | client function → route (via contract) |
| `handles` | `http_route` → handler function |
| `reads` / `writes` / `returns` | function → attribute (`x.attr` read or assigned, `x` a parameter annotated with a model) / function → model (return annotation); route → request model (`reads`) and response model (`returns`) |
| `implements` | code → requirement (from references; `inherited` when it comes from the file or the class) |
| `verifies` | test → requirement, listing the acceptance criteria (from markers) |
| `covers` | test → function: one line of its body ran in that test (per-test coverage) |

Node ids are `<kind>:<qualified name>` (Python: dotted module path; JavaScript: file path
`::` name), so they do not change when unrelated code changes. `graph.json` carries
`schema_version` (`1.x`); its JSON schema ships with the tool (`ayintegrity/graph/schema.json`).

Python calls are resolved statically: imports (absolute, relative, aliased, inside functions),
re-exports through packages, module-level aliases, `self.method` / `cls.method` including base
classes. Other calls by name become `external` nodes; calls on local objects
(`items.append`) are not named.

### Extractors (plugins)

| Extractor | Reads |
|---|---|
| `python` | modules, functions with typed signatures, classes, calls, docstring references (AST) |
| `pydantic` | models and attributes, read statically (classes whose bases reach `pydantic.BaseModel`) |
| `fastapi` | routes, operation ids, handlers, request/response models (recorded by `ayintegrity contracts`; else routes only, from `openapi.json`) |
| `js-esm` | ES modules, functions, classes and methods, JSDoc references (text, always); event handlers, calls, requests (tree-sitter, `js` extra) |

New stacks are added as extractor plugins (entry point group `ayintegrity.extractors`): an
entry point names a class whose instances have `name`, `suffixes` and
`extract(sources, options) -> Extraction` (units with references, nodes, edges, errors).
A component lists its extractors; without a list, files go to `python` / `js-esm` by suffix.

JavaScript (`js-esm`): references are read as text, so `trace` works without the `js` extra;
`graph` needs it when JavaScript files are in the code paths (missing: exit 2). Event handlers
(`el.addEventListener("click", …)`, `el.onclick = …`) are `ui_handler` nodes named
`<element>.<event>`: the element is the variable or property (`saveButton`, `this.button`),
`#id` for `getElementById("id")`, the selector for `querySelector("…")`; a second handler of
the same name in a module gets `#2`. The calls in an inline handler belong to the handler; a
handler given by name calls that function. Calls are resolved within the module (`f()`,
`this.m()` in a class) and through relative imports (named, aliased, `export {a as b}`,
namespace `ns.f()`, default); calls to browser or package APIs are left out (no `external`
nodes). Each exported function of the API client whose name is an `operationId` gets a
`requests` edge to the route of that operation.

### Views

- **System view** — all nodes, grouped by component and layer (SVG via Graphviz).
- **Workflow view per requirement** (`ayintegrity graph --req TR-FUN-400`) — the nodes that
  implement the requirement or its descendants, the nodes on paths between them (calls, and
  client function → route → server handler) and the nodes they call directly, the routes and
  UI event handlers leading to them (from UI handler down to models), and the requirement's tests with
  the nodes each one runs; tests of other requirements running these nodes are counted.
  Rendered as Mermaid (readable in VS Code / GitHub) under `docs/graph/`, one page per
  top-level functional requirement; `--req` prints the view of any requirement.
- **JSON** (`graph.json`) — for other tools and for `trace` / `report`.

Example (simplified):

```mermaid
flowchart LR
  H[ui: onPickSpeaker] --> C[api.saveTranscript]
  C --> R[PUT /api/jobs/{id}/transcript]
  R --> S[services.transcripts.save]
  S --> M[(Transcript.words)]
  T1([test_reassign_part]) -. covers .-> H
  T1 -. covers .-> S
```
