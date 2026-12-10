<!-- version: 8 | path: tools/ay-integrity/docs/configuration.md | project: AyFondation/ay-integrity -->
# Configuration

Everything lives in the project's `pyproject.toml`, section `[tool.ayintegrity]`.
Paths are relative to the repository root.

```toml
[tool.ayintegrity]
prefix = "TR"                                   # requirement id prefix

[tool.ayintegrity.trace]
requirements_dir = "requirements"
types = ["FUN", "TEC"]
matrix = "requirements/TRACEABILITY.md"         # generated output
code_paths = ["app"]
test_paths = ["tests"]
code_keyword = "Requirements:"                  # Python docstring line
js_tag = "@requirements"                        # JSDoc tag
header_field = "requirements:"                  # file header field
test_marker = "req"
enforce_priorities = ["must", "should"]         # approved `could` requirements are reported, not enforced
exclude = ["**/__init__.py"]                    # T020 exclusions (globs)

[tool.ayintegrity.contracts]
openapi_app = "app.server.main:create_app"      # factory or app object; or set openapi_file only
openapi_file = "contracts/openapi.json"
js_contracts = "app/ui/js/contracts.js"
api_client = "app/ui/js/api.js"
allow_unused_operations = ["GET /api/health"]   # R004 allow-list

[tool.ayintegrity.components.server]
extractors = ["python", "pydantic", "fastapi"]
paths = ["app/server"]
coverage_min = 85                               # lines + branches

[tool.ayintegrity.components.ui]
extractors = ["js-esm"]
paths = ["app/ui/js"]
coverage_min = 85
typecheck_js = true                             # R010 via tsc --checkJs

[tool.ayintegrity.layers]                       # left may import right, never the reverse
"app.server" = ["api", "services", "pipeline", "adapters", "models"]

[tool.ayintegrity.graph]
output_dir = "docs/graph"
formats = ["mermaid", "svg", "json"]

[tool.ayintegrity.mutation]
paths = ["app/server/services", "app/server/pipeline/merge.py"]
blocking = false

[tool.ayintegrity.rules]                        # severity overrides
T031 = "error"
```

| Key | Default | Notes |
|---|---|---|
| `prefix` | — | required |
| `trace.types` | `["FUN", "TEC"]` | file names and ids use them |
| `trace.enforce_priorities` | `["must", "should"]` | priorities whose approved requirements are enforced (`T010`–`T013`) |
| `trace.exclude` | `[]` | globs excluded from orphan detection (`T020`) |
| `trace.header_files` | `Makefile`, `.gitignore`, `.dockerignore`, `.gitattributes`, `.editorconfig`, `.env.example` | file names without a suffix whose `#` header carries references (`T021` warns about unreadable code paths) |
| `components.*.extractors` | `[]` | empty: `python` for `.py`, `js-esm` for `.js` / `.mjs`; other names come from installed plugins (unknown name: exit 2) |
| `contracts.api_client` | — | the UI module holding every HTTP call: R001–R004 (and `requests` edges) when set; needs the `js` extra (missing: exit 2) and the committed `openapi_file`; module not found: exit 2 |
| `contracts.allow_unused_operations` | `[]` | `METHOD /path` entries without client function on purpose (R004) |
| `components.*.coverage_min` | `85` | per component, lines + branches |
| `components.*.typecheck_js` | `false` | `R010` in `check`: `tsc` on the `.js` / `.mjs` files of the component's `paths`, configuration generated (no `tsconfig.json`); requires Node + `typescript` (dev only; missing: exit 2) |
| `layers.<package>` | — | layers of `<package>` (a top-level package or a sub-package), highest first: a layer may import those after it, never those before; `"a : b"` siblings may import each other, `"a \| b"` siblings may not. The package is looked for at the root, in `trace.code_paths` and their parents (not found: exit 2). Needs the `layers` extra (missing: exit 2) |
| `graph.formats` | `["mermaid", "json"]` | `json` → `graph.json`, `mermaid` → one page per top-level functional requirement, `svg` → `system.svg` (needs the Graphviz `dot` executable, else skipped with a notice) |
| `mutation.paths` | `[]` | files or directories mutated by `ayintegrity mutation` (required by it) |
| `mutation.blocking` | `false` | `true` turns surviving mutants (`T060`) into errors |
