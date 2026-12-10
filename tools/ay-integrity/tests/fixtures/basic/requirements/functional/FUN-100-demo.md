<!-- version: 1 | path: tools/ay-integrity/tests/fixtures/basic/requirements/functional/FUN-100-demo.md | project: AyFondation/ay-integrity -->
# FUN-100 — Demo feature

### XX-FUN-100 — Demo feature
- **Status**: approved
- **Priority**: must
- **Statement**: The system SHALL do the demo.
- **Acceptance criteria**:
  1. `XX-FUN-100.1` The demo runs end to end.
- **Verification**: test
- **Source**: fixture

### XX-FUN-110 — Multi-line requirement
- **Status**: approved
- **Priority**: should
- **Parent**: XX-FUN-100
- **Statement**: When the user asks, the system SHALL answer
  on two lines.
- **Rationale**: tests multi-line values.
- **Acceptance criteria**:
  1. `XX-FUN-110.1` First criterion
     continued on a second line.
  2. `XX-FUN-110.2` Second criterion.
- **Verification**: test
- **Source**: fixture
- **Notes**: see `XX-TEC-100`.

### XX-FUN-120 — Old behaviour
- **Status**: deprecated
- **Priority**: could
- **Parent**: XX-FUN-100
- **Statement**: The system MAY do the old thing.
- **Verification**: inspection
- **Source**: fixture
