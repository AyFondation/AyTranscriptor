<!-- version: 2 | path: tools/ay-integrity/requirements/technical/TEC-300-quality.md | project: AyFondation/ay-integrity -->
# TEC-300 — Quality of the tool

### AYI-TEC-300 — Quality of the tool
- **Status**: approved
- **Priority**: must
- **Statement**: The tool SHALL pass its own gates on its own repository (dogfooding) and be
  tested on fixture projects that cover each supported stack.
- **Acceptance criteria**:
  1. `AYI-TEC-300.1` `ayintegrity check`, `pytest`, `ayintegrity trace`, `ayintegrity report` run
     on `tools/ay-integrity/` with no error.
- **Verification**: test
- **Source**: owner decision 2026-12-03

### AYI-TEC-310 — Fixture projects
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-300
- **Statement**: The test suite SHALL include fixture projects with expected outputs: a FastAPI +
  ES-module UI project, and a non-FastAPI project providing its own OpenAPI file.
- **Acceptance criteria**:
  1. `AYI-TEC-310.1` Each fixture holds its requirements, code, tests and the expected matrix,
     graph and findings; defects are injected per test from a clean base.
- **Verification**: test
- **Source**: conversation 2026-12-03 (genericity proven by tests)

### AYI-TEC-320 — Coverage of the tool
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-300
- **Statement**: Line and branch coverage of the tool SHALL be at least 90 %.
- **Acceptance criteria**:
  1. `AYI-TEC-320.1` The tool's own `report` gate uses `coverage_min = 90`.
- **Verification**: test
- **Source**: conversation 2026-12-03

### AYI-TEC-330 — Static analysis
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-300
- **Statement**: The tool's code SHALL pass `ruff` and `mypy --strict`.
- **Acceptance criteria**:
  1. `AYI-TEC-330.1` Both run clean in CI.
- **Verification**: test
- **Source**: project conventions
