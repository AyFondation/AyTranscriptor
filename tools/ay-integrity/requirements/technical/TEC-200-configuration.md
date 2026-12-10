<!-- version: 2 | path: tools/ay-integrity/requirements/technical/TEC-200-configuration.md | project: AyFondation/ay-integrity -->
# TEC-200 — Configuration

### AYI-TEC-200 — Configuration
- **Status**: approved
- **Priority**: must
- **Statement**: The tool SHALL be configured only through `[tool.ayintegrity]` in the project's
  `pyproject.toml`, as documented in `docs/configuration.md`.
- **Acceptance criteria**:
  1. `AYI-TEC-200.1` The tool finds `pyproject.toml` from the current directory upwards; all paths
     are relative to its directory.
- **Verification**: test
- **Source**: docs/configuration.md v1

### AYI-TEC-210 — Validation and defaults
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-200
- **Statement**: The configuration SHALL be validated with typed defaults; an error names the key.
- **Acceptance criteria**:
  1. `AYI-TEC-210.1` Unknown key, wrong type or missing `prefix` → exit 2 with the key path.
  2. `AYI-TEC-210.2` Defaults are those of `docs/configuration.md`; a test compares them.
- **Verification**: test
- **Source**: docs/configuration.md v1

### AYI-TEC-220 — Rule severities
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-200
- **Statement**: Each rule SHALL have the default severity of `docs/rules.md`, overridable to
  `error`, `warning` or `off` in `[tool.ayintegrity.rules]`.
- **Acceptance criteria**:
  1. `AYI-TEC-220.1` Defaults in code equal the catalogue (test parses `docs/rules.md`).
  2. `AYI-TEC-220.2` An unknown rule code in the configuration is a configuration error.
- **Verification**: test
- **Source**: docs/rules.md v1

### AYI-TEC-230 — Enforced priorities
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-200
- **Statement**: `trace.enforce_priorities` (default `["must", "should"]`) SHALL define which
  approved requirements are enforced by `T010`–`T013`; others are reported as information.
- **Rationale**: approved `could` requirements (options not yet planned) must not fail the build.
- **Acceptance criteria**:
  1. `AYI-TEC-230.1` An approved `could` requirement without code gives no error with the default,
     and `T010` when `could` is added to the list.
- **Verification**: test
- **Source**: owner approval of all requirements, including `could`, 2026-12-03
- **Notes**: alternative — a `Target` field (release/phase) per requirement; keep priority-based for now?
