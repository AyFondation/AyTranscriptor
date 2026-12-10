<!-- version: 5 | path: tools/ay-integrity/requirements/functional/FUN-300-pytest.md | project: AyFondation/ay-integrity -->
# FUN-300 — Test integration (pytest plugin)

### AYI-FUN-300 — Test integration
- **Status**: approved
- **Priority**: must
- **Statement**: A pytest plugin, active when ay-integrity is installed and configured, SHALL
  record for each test its claimed criteria, level, result and executed code.
- **Acceptance criteria**:
  1. `AYI-FUN-300.1` Running pytest on the fixture project writes a test-run file consumed by
     `trace` and `report`, without any change to the project's pytest command.
- **Verification**: test
- **Source**: docs/testing-strategy.md v1

### AYI-FUN-310 — Markers
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-300
- **Statement**: The plugin SHALL register the `req` marker and the level markers `unit`,
  `integration`, `functional`; optional markers (such as `models`, `slow`) are declared by the
  project in its own pytest configuration.
- **Acceptance criteria**:
  1. `AYI-FUN-310.1` Markers are usable with `--strict-markers` without project configuration.
  2. `AYI-FUN-310.2` `T041` is reported for a test without exactly one level marker or without `req`.
- **Verification**: test
- **Source**: docs/testing-strategy.md v1

### AYI-FUN-320 — Per-test Python coverage
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-300
- **Statement**: The plugin SHALL record which Python lines and branches each test executes.
- **Acceptance criteria**:
  1. `AYI-FUN-320.1` Uses coverage.py dynamic contexts (one context per test id); works with
     pytest-cov when present.
  2. `AYI-FUN-320.2` Code executed in the server thread started by functional tests is attributed
     to the running test.
- **Verification**: test
- **Source**: docs/testing-strategy.md v1

### AYI-FUN-330 — Per-test JavaScript coverage
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-300
- **Statement**: For Playwright tests, the plugin SHALL collect V8 precise coverage of the
  configured UI files and map it to lines and functions.
- **Acceptance criteria**:
  1. `AYI-FUN-330.1` A fixture provided by the plugin starts precise coverage via CDP before the
     test and stores the result per test.
  2. `AYI-FUN-330.2` Coverage is mapped to source lines of files under the UI component paths;
     other scripts are ignored.
  3. `AYI-FUN-330.3` Lines only, no branches: a code line (comments and blank lines excluded) is
     covered when one of its code characters ran; executed lines are linked to the JavaScript
     functions holding them.
  4. `AYI-FUN-330.4` Once a browser test ran, every UI file counts in its component's coverage;
     a file no page loaded is fully uncovered.
- **Verification**: test
- **Source**: docs/testing-strategy.md v1; 330.3–330.4 owner decision 2026-12-08 (post-mortem J44)
- **Notes**: delivery phase 2 (with the UI split). Chromium only; across navigations only when
  launched with the plugin's `CHROMIUM_ARGS` (post-mortem J42).

### AYI-FUN-340 — Runtime contract validation (R030)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-300
- **Statement**: During functional tests, the plugin SHALL validate every HTTP request and
  response between the browser and the application against the OpenAPI contract.
- **Acceptance criteria**:
  1. `AYI-FUN-340.1` A response field missing or of the wrong type fails the test with `R030`,
     the operation and the JSON path.
  2. `AYI-FUN-340.2` Requests to other origins are not validated (they are reported by the
     project's own checks).
  3. `AYI-FUN-340.3` A request under the API prefix (the leading path segments shared by every
     operation) that matches no operation, or a response status the operation does not document,
     fails the test with `R030`.
  4. `AYI-FUN-340.4` The built-in schema check covers types, required fields, enums, `const`,
     `$ref`, `anyOf`/`oneOf`/`allOf`, `additionalProperties`, `items`, `nullable`; value
     constraints (`minimum`, `pattern`, `format`…) and request path / query parameters (checked
     statically by `R003`) are not validated at runtime; non-JSON bodies neither.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (option B + runtime validation); 340.3–340.4 owner
  decision 2026-12-08 (post-mortem J44)
- **Notes**: delivery phase 2.

### AYI-FUN-350 — Test results
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-300
- **Statement**: The test-run file SHALL contain, per test: node id, level, criteria, outcome,
  duration, and covered code per component.
- **Acceptance criteria**:
  1. `AYI-FUN-350.1` Outcomes passed, failed, error, skipped, xfailed are distinguished; skipped
     tests do not verify a criterion.
  2. `AYI-FUN-350.2` A partial run (`-k`, `-m`) is flagged; `report` refuses to gate on it unless
     `--allow-partial`.
- **Verification**: test
- **Source**: proposal
