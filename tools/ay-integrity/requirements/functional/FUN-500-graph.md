<!-- version: 4 | path: tools/ay-integrity/requirements/functional/FUN-500-graph.md | project: AyFondation/ay-integrity -->
# FUN-500 — Workflow graph

### AYI-FUN-500 — Workflow graph
- **Status**: approved
- **Priority**: must
- **Statement**: The tool SHALL build one graph of the project (requirements, UI handlers, client
  calls, routes, functions, models, attributes, tests) and render it as a whole and per requirement.
- **Acceptance criteria**:
  1. `AYI-FUN-500.1` On the fixture project, the graph equals the expected graph stored with the
     fixture (node and edge sets).
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1; owner request 2026-12-03

### AYI-FUN-510 — Python extraction
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-500
- **Statement**: The `python` extractor SHALL produce module, class and function nodes with typed
  signatures, and `calls` edges resolved statically within the project.
- **Acceptance criteria**:
  1. `AYI-FUN-510.1` Calls through imports, `self.method`, module attributes and simple aliases
     are resolved; unresolved calls are kept as external.
  2. `AYI-FUN-510.2` Signatures include parameter names, annotations and return annotation.
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1

### AYI-FUN-520 — Models and routes extraction
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-500
- **Statement**: The `pydantic` and `fastapi` extractors SHALL produce model and attribute nodes,
  route nodes, and the `handles`, `reads`, `writes`, `returns` edges.
- **Acceptance criteria**:
  1. `AYI-FUN-520.1` Each route node has method, path, operationId and its handler function.
  2. `AYI-FUN-520.2` Request and response models of a route are linked; attribute accesses
     `x.attr` on parameters annotated with a model give `reads` / `writes` edges.
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1

### AYI-FUN-530 — JavaScript extraction
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-500
- **Statement**: The `js-esm` extractor SHALL produce module, function and event-handler nodes,
  `calls` edges, and `requests` edges from client functions to routes.
- **Acceptance criteria**:
  1. `AYI-FUN-530.1` Event handlers registered with `addEventListener` or `on<event>` are nodes
     named after element and event.
  2. `AYI-FUN-530.2` Calls to imported functions across modules are resolved.
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1
- **Notes**: delivery phase 2.

### AYI-FUN-540 — Requirement and test edges
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-500
- **Statement**: The graph SHALL contain `implements` edges (code → requirement), `verifies`
  edges (test → criterion) and `covers` edges (test → function, from per-test coverage).
- **Acceptance criteria**:
  1. `AYI-FUN-540.1` A function is covered by a test when at least one of its lines ran in that test.
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1

### AYI-FUN-550 — Views
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-500
- **Statement**: `ayintegrity graph` SHALL write the graph as JSON, a Mermaid workflow per
  top-level functional requirement, and optionally a system SVG.
- **Acceptance criteria**:
  1. `AYI-FUN-550.1` `graph.json` follows a versioned JSON schema shipped with the tool.
  2. `AYI-FUN-550.2` A workflow view shows the nodes implementing the requirement and its
     descendants, the paths between them from the UI handlers calling them (through the API
     client and its routes) down to models, and the tests covering them.
  3. `AYI-FUN-550.3` Output is deterministic (stable ordering); SVG is skipped with a notice when
     Graphviz is missing.
  4. `AYI-FUN-550.4` `--req X` renders the view of any requirement.
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1; 550.2 clarified by owner decision 2026-12-04
  (UI handlers and API requests included)
