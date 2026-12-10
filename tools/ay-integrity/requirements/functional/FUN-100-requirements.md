<!-- version: 2 | path: tools/ay-integrity/requirements/functional/FUN-100-requirements.md | project: AyFondation/ay-integrity -->
# FUN-100 — Read and validate requirements

### AYI-FUN-100 — Read and validate requirements
- **Status**: approved
- **Priority**: must
- **Statement**: The tool SHALL read the requirement files of a project and report every format
  error with file, line and rule code.
- **Acceptance criteria**:
  1. `AYI-FUN-100.1` On the fixture project with valid requirements, `ayintegrity trace
     --format-only` exits 0; with one injected error per rule, it exits 1 and reports each one.
- **Verification**: test
- **Source**: docs/requirements-format.md v1; conversation 2026-12-03

### AYI-FUN-110 — Parse requirement blocks
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-100
- **Statement**: The tool SHALL parse each `### <ID> — <title>` block with its fields and
  acceptance criteria into a structured model.
- **Acceptance criteria**:
  1. `AYI-FUN-110.1` Fields Status, Priority, Parent, Statement, Rationale, Acceptance criteria,
     Verification, Source, Notes are extracted, multi-line values included.
  2. `AYI-FUN-110.2` Each criterion gives its id and text; criteria are attached to their requirement.
  3. `AYI-FUN-110.3` Every parsed element keeps its file path and line number.
- **Verification**: test
- **Source**: docs/requirements-format.md v1

### AYI-FUN-120 — Validate format (T003)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-100
- **Statement**: The tool SHALL report rule `T003` for malformed requirements.
- **Acceptance criteria**:
  1. `AYI-FUN-120.1` Detected: duplicate id; id not matching `<prefix>-<type>-<NNN>`; type not
     configured; id area not matching the file name; missing required field; unknown status,
     priority or verification value.
  2. `AYI-FUN-120.2` Detected: missing parent (non-`…00` id), unknown parent, parent of another type.
  3. `AYI-FUN-120.3` Detected: `Verification: test` without criteria; criterion id not
     `<requirement id>.<n>` or numbering not 1, 2, 3…
- **Verification**: test
- **Source**: docs/rules.md v1

### AYI-FUN-130 — Resolve cross-references (T001, T002)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-100
- **Statement**: The tool SHALL check every id quoted in requirement texts, code and tests.
- **Acceptance criteria**:
  1. `AYI-FUN-130.1` An id that matches no requirement or criterion is reported `T001` with its location.
  2. `AYI-FUN-130.2` A reference to a `deprecated` requirement is reported `T002`.
- **Verification**: test
- **Source**: docs/rules.md v1

### AYI-FUN-140 — Hierarchy and statistics
- **Status**: approved
- **Priority**: should
- **Parent**: AYI-FUN-100
- **Statement**: The tool SHALL give the requirement tree and counts per type, area, status and priority.
- **Acceptance criteria**:
  1. `AYI-FUN-140.1` `ayintegrity trace --summary` prints the counts; `--json` gives them as JSON.
  2. `AYI-FUN-140.2` Descendants of an id (`X` and all requirements whose parent chain contains `X`)
     are computable and used by `--req` options everywhere.
- **Verification**: test
- **Source**: docs/requirements-format.md v1 (matching rules)
