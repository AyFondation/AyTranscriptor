<!-- version: 5 | path: tools/ay-integrity/requirements/functional/FUN-400-contracts.md | project: AyFondation/ay-integrity -->
# FUN-400 — Contracts and call coherence

### AYI-FUN-400 — Contracts and call coherence
- **Status**: approved
- **Priority**: must
- **Statement**: The tool SHALL generate the API contracts from the server and SHALL check that
  the UI's calls and data usage agree with them.
- **Acceptance criteria**:
  1. `AYI-FUN-400.1` On the fixture project with one injected mismatch per rule `R001`–`R011`,
     `ayintegrity check` reports each one with its location.
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1

### AYI-FUN-410 — Generate OpenAPI
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-400
- **Statement**: `ayintegrity contracts` SHALL write the OpenAPI document of the configured
  application (factory or object), formatted deterministically.
- **Acceptance criteria**:
  1. `AYI-FUN-410.1` The app is loaded in a subprocess of the project's interpreter; no network,
     no project settings file read beyond what the factory does.
  2. `AYI-FUN-410.2` Keys sorted, 2-space indentation, final newline; identical output on reruns.
  3. `AYI-FUN-410.3` Projects without FastAPI can point `openapi_file` to a document they produce.
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1

### AYI-FUN-420 — Generate JS contracts
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-400
- **Statement**: `ayintegrity contracts` SHALL generate an ES module with the route constants and a
  JSDoc `@typedef` per schema of the OpenAPI document.
- **Acceptance criteria**:
  1. `AYI-FUN-420.1` One `ROUTES` entry per operation (`operationId` → method + path template).
  2. `AYI-FUN-420.2` Typedefs cover objects, arrays, enums, nullable fields, optional vs required
     properties, `$ref`, `oneOf`/`anyOf` (as unions).
  3. `AYI-FUN-420.3` `tsc --checkJs --noEmit` accepts the generated module.
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1

### AYI-FUN-430 — Stale contracts (R011)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-400
- **Statement**: `ayintegrity contracts --check` and `ayintegrity check` SHALL report `R011` when
  the committed contracts differ from a fresh generation.
- **Acceptance criteria**:
  1. `AYI-FUN-430.1` A model field added without regeneration gives `R011` naming the file and
     the first difference.
- **Verification**: test
- **Source**: docs/rules.md v1

### AYI-FUN-440 — Client ↔ route checks (R001–R004)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-400
- **Statement**: The tool SHALL check the API client module against the contract and forbid HTTP
  calls elsewhere in the UI.
- **Acceptance criteria**:
  1. `AYI-FUN-440.1` `R001`: exported client function with no operation of the same `operationId`.
  2. `AYI-FUN-440.2` `R002`: `fetch(`, `new EventSource(`, `XMLHttpRequest` or a string starting
     with `/api/` outside the client module.
  3. `AYI-FUN-440.3` `R003`: route used with another method, path parameter count/names differing,
     unknown query parameter, body sent to an operation without body or missing for a required body.
  4. `AYI-FUN-440.4` `R004`: operation without client function, unless allow-listed.
  5. `AYI-FUN-440.5` A request is recognised in a client function in two written forms, both
     checked by `R003`: (a) a call whose first argument is `ROUTES.<operationId>` or
     `ROUTES["<operationId>"]` and whose optional second argument is an object literal with the
     keys `path`, `query`, `body`; (b) `fetch(<url>, {method, body})` or `new EventSource(<url>)`
     with a string or template literal URL, where `${…}` segments are path parameters and
     `?key=` pairs are query parameters.
  6. `AYI-FUN-440.6` URL builder: an exported client function returning a string or template
     literal starting with `/api/` (for elements loading it themselves, e.g. `<audio src>`) is
     checked by `R003` as a `GET` request of its operation (path, path parameters, query).
  7. `AYI-FUN-440.7` Every access to the API in the client module is checked: `R003` reports
     (a) an exported client function with no request (440.5) and no URL (440.6); (b) a `fetch`
     or `EventSource` with a computed URL, unless it is in a non-exported function of the
     client every call of which passes a route (`ROUTES.<operationId>`) as first argument (the
     shared helper); (c) any `XMLHttpRequest`; (d) a string starting with `/api/` that is part
     of no checked request or URL.
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1; 440.5 owner decision 2026-12-08 (post-mortem J35);
  440.6–440.7 owner decision 2026-12-08 (every access to the API server is checked)
- **Notes**: delivery phase 2 (with the UI split).

### AYI-FUN-450 — UI type check (R010)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-400
- **Statement**: When `typecheck_js` is on, `ayintegrity check` SHALL run the TypeScript compiler
  in check-only mode on the UI component and report its errors as `R010`.
- **Acceptance criteria**:
  1. `AYI-FUN-450.1` A read of an unknown field on a typed value (including inside `.map`/`.filter`
     callbacks) is reported with file, line and message.
  2. `AYI-FUN-450.2` A missing Node/TypeScript installation gives a clear setup error, not a crash.
  3. `AYI-FUN-450.3` The compiler configuration is generated by the tool (no `tsconfig.json`
     needed in the project).
- **Verification**: test
- **Source**: owner decision 2026-12-03 (option B)
- **Notes**: delivery phase 2.
