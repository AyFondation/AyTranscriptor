<!-- version: 2 | path: tools/ay-integrity/requirements/functional/FUN-900-mutation.md | project: AyFondation/ay-integrity -->
# FUN-900 — Mutation testing report

### AYI-FUN-900 — Mutation testing report
- **Status**: approved
- **Priority**: should
- **Statement**: `ayintegrity mutation` SHALL run mutation testing on the configured paths and
  report surviving mutants per requirement; it SHALL NOT fail unless `mutation.blocking` is true.
- **Acceptance criteria**:
  1. `AYI-FUN-900.1` Each surviving mutant is listed with file, line, mutation and the
     requirements referenced by the mutated function.
  2. `AYI-FUN-900.2` Exit code 0 with surviving mutants when `blocking = false`, 1 when `true`.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (non-blocking)
- **Notes**: delivery phase 3.
