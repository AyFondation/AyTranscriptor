<!-- version: 4 | path: tools/ay-integrity/requirements/functional/FUN-200-traceability.md | project: AyFondation/ay-integrity -->
# FUN-200 — Trace requirements to code and tests

### AYI-FUN-200 — Trace requirements to code and tests
- **Status**: approved
- **Priority**: must
- **Statement**: `ayintegrity trace` SHALL establish, for every requirement and criterion, the code
  that implements it and the tests that verify it, and SHALL report gaps as rule errors.
- **Acceptance criteria**:
  1. `AYI-FUN-200.1` On the fixture project, the computed matrix equals the expected matrix
     stored with the fixture.
- **Verification**: test
- **Source**: docs/approach.md v1

### AYI-FUN-210 — Extract references from code
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-200
- **Statement**: The tool SHALL extract requirement references from file headers, Python
  docstrings and JavaScript JSDoc, using the configured keywords.
- **Acceptance criteria**:
  1. `AYI-FUN-210.1` Python: module, class, function and method docstrings with the code keyword
     line (default `Requirements:`); the reference is attached to the qualified name.
  2. `AYI-FUN-210.2` JavaScript: JSDoc blocks with the tag (default `@requirements`) attached to the
     following function, method or exported const function.
  3. `AYI-FUN-210.3` File header field (default `requirements:`) in Python, JS, HTML, CSS, YAML,
     TOML, Markdown and Dockerfile comment syntaxes; a list ending with a comma continues on the
     next line(s) of the same comment.
  4. `AYI-FUN-210.4` Several ids separated by commas and/or spaces; invalid tokens reported `T001`.
- **Verification**: test
- **Source**: docs/requirements-format.md v1

### AYI-FUN-220 — Extract references from tests
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-200
- **Statement**: The tool SHALL know, for every collected test, the criteria it claims and its
  level, from the pytest plugin (`AYI-FUN-300`).
- **Acceptance criteria**:
  1. `AYI-FUN-220.1` Markers on functions, classes and modules (`pytestmark`) are merged per test;
     parametrized tests count once per parameter set.
  2. `AYI-FUN-220.2` A `req` marker naming a requirement instead of a criterion is reported `T001`
     with a hint to name the criterion.
- **Verification**: test
- **Source**: docs/requirements-format.md v1

### AYI-FUN-230 — Implementation and verification gaps (T010, T011)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-200
- **Statement**: For enforced requirements, the tool SHALL report `T010` when no code references the
  requirement or a descendant, and `T011` when a `test`-verified criterion has no test.
- **Acceptance criteria**:
  1. `AYI-FUN-230.1` Code referencing a descendant counts as implementing the ancestor; code
     referencing only an ancestor does not implement the descendant.
  2. `AYI-FUN-230.2` Requirements with `Verification: inspection` or `analysis` need no test; they
     are listed with their verification method.
  3. `AYI-FUN-230.3` Non-enforced requirements (`draft`, or priority outside
     `enforce_priorities`) are reported as information, never as errors.
- **Verification**: test
- **Source**: docs/rules.md v1; owner approval of `could` requirements 2026-12-03

### AYI-FUN-240 — Orphan code (T020)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-200
- **Statement**: The tool SHALL report `T020` for code that references no requirement.
- **Acceptance criteria**:
  1. `AYI-FUN-240.1` Reported: a file under `code_paths` without header references; a public
     Python function, class or method, or an exported JS function, without own or inherited reference.
  2. `AYI-FUN-240.2` Private helpers (`_name`, non-exported JS) inherit the file references.
  3. `AYI-FUN-240.3` Configurable exclusions (glob list), e.g. generated files and `__init__.py`
     without code.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (orphans = error)

### AYI-FUN-250 — Traceability matrix
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-200
- **Statement**: The tool SHALL write the matrix file with, per requirement and criterion: title,
  status, priority, implementing code, tests with result, and state.
- **Acceptance criteria**:
  1. `AYI-FUN-250.1` States: ✅ implemented and verified, ⚠ implemented not verified, ❌ not
     implemented, ⏸ not enforced; tests failing make the state ⚠.
  2. `AYI-FUN-250.2` The file starts with a "generated — do not edit" banner and requirement
     coverage per type and priority (% verified).
  3. `AYI-FUN-250.3` The output is deterministic: two runs on the same inputs give identical files.
  4. `AYI-FUN-250.4` `--check` fails when the committed matrix differs from a fresh one.
- **Verification**: test
- **Source**: conversation 2026-12-03

### AYI-FUN-260 — Queries
- **Status**: approved
- **Priority**: should
- **Parent**: AYI-FUN-200
- **Statement**: The tool SHALL answer "what implements / verifies X" and "what does this change touch".
- **Acceptance criteria**:
  1. `AYI-FUN-260.1` `trace --req X` lists code and tests of `X` and its descendants.
  2. `AYI-FUN-260.2` `trace --diff <git-ref>` lists the requirements whose code or tests changed
     since the reference, and the tests to run.
- **Verification**: test
- **Source**: conversation 2026-12-03

### AYI-FUN-270 — Inspection and analysis evidence
- **Status**: approved
- **Priority**: could
- **Parent**: AYI-FUN-200
- **Statement**: The tool MAY record evidence for requirements verified by inspection or analysis
  (reviewer, date, report link) and show it in the matrix.
- **Acceptance criteria**:
  1. `AYI-FUN-270.1` An evidence entry referencing a criterion marks it verified in the matrix.
- **Verification**: test
- **Source**: proposal
- **Notes**: where to store evidence — a `requirements/evidence/` folder? To decide.

### AYI-FUN-280 — Configuration files without a suffix
- **Status**: approved
- **Priority**: should
- **Parent**: AYI-FUN-200
- **Statement**: The tool SHALL read the header references of the configuration files that have
  no suffix but a known name, and SHALL warn when a configured code path holds no file it can
  read.
- **Rationale**: in AyTranscriptor, `TR-TEC-450` is implemented by `.gitignore` and
  `.dockerignore` and stays `T010` although they carry a header; `Makefile` is listed in
  `code_paths` and silently ignored.
- **Acceptance criteria**:
  1. `AYI-FUN-280.1` A `requirements:` field in the `#` header of `Makefile`, `.gitignore`,
     `.dockerignore`, `.gitattributes`, `.editorconfig` and `.env.example` is read like the
     headers of `AYI-FUN-210.3`; the list of names is configurable (`[tool.ayintegrity.trace]
     header_files`).
  2. `AYI-FUN-280.2` A path of `code_paths` (file or directory) that holds no file whose header
     the tool can read is reported by `trace` with a new warning rule `T021`, naming the path.
- **Verification**: test
- **Source**: AyTranscriptor problem journal J112 (2026-12-10); approved by the owner 2026-12-10

