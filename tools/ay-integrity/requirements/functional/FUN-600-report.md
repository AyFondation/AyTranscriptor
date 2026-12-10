<!-- version: 5 | path: tools/ay-integrity/requirements/functional/FUN-600-report.md | project: AyFondation/ay-integrity -->
# FUN-600 — Relevance report and gates

### AYI-FUN-600 — Relevance report and gates
- **Status**: approved
- **Priority**: must
- **Statement**: `ayintegrity report` SHALL combine requirements, graph and test run to show, per
  requirement, whether its code is verified by its own tests, and SHALL fail on gate errors.
- **Acceptance criteria**:
  1. `AYI-FUN-600.1` On the fixture project, each of `T012`, `T013`, `T030`, `T031`, `T040` is
     produced by its injected defect and absent otherwise.
- **Verification**: test
- **Source**: docs/testing-strategy.md v1

### AYI-FUN-610 — Failing and missing tests (T012, T013)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-600
- **Statement**: The report SHALL give `T012` for a criterion whose tests failed and `T013` for an
  enforced top-level functional requirement without a `functional` test of it or a descendant.
- **Acceptance criteria**:
  1. `AYI-FUN-610.1` A criterion verified by one passing and one failing test is `T012`.
- **Verification**: test
- **Source**: docs/rules.md v1

### AYI-FUN-620 — Unproven traces (T030)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-600
- **Statement**: The report SHALL give `T030` when a test claims criterion `X.n` but executes no
  function referencing `X` or a descendant. Only requirements verified by `test` are judged: a
  test supporting an `analysis` or `inspection` requirement executes no product code by design.
- **Acceptance criteria**:
  1. `AYI-FUN-620.1` A test marked `X.1` that only executes code of `Y` gives `T030` naming the test.
  2. `AYI-FUN-620.2` A test also marked `static` (it inspects files and does not run product
     code, e.g. "only `config.py` reads `os.environ`") is not judged by `T030`; it still verifies
     its criteria in the matrix, and the report lists static tests separately so they stay
     visible.
- **Verification**: test
- **Source**: docs/rules.md v1; criterion 620.2: owner decision 2026-12-03 (option b, journal J19)

### AYI-FUN-630 — Incidental coverage (T031)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-600
- **Statement**: The report SHALL give `T031` for a function referencing `X` that is executed only
  by tests not claiming a criterion of `X` (or a descendant).
- **Acceptance criteria**:
  1. `AYI-FUN-630.1` The finding names the function, `X`, and the tests that executed it.
- **Verification**: test
- **Source**: docs/rules.md v1

### AYI-FUN-640 — Coverage gates (T040)
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-600
- **Statement**: The report SHALL compute line + branch coverage per component and give `T040`
  below the component threshold.
- **Acceptance criteria**:
  1. `AYI-FUN-640.1` Server and UI percentages are computed separately with the formula
     (covered lines + covered branches) / (lines + branches).
  2. `AYI-FUN-640.2` The finding lists the requirements whose code contributes most to the
     uncovered part (where relevant tests are missing).
- **Verification**: test
- **Source**: owner decision 2026-12-03 (85 % server and UI)

### AYI-FUN-650 — Per-requirement report
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-600
- **Statement**: The report SHALL show, per requirement: criteria → tests (level, outcome) → code
  nodes → covered by own tests / incidentally / not at all.
- **Acceptance criteria**:
  1. `AYI-FUN-650.1` Output as terminal text and as Markdown file; `--req X` limits it to `X` and descendants.
  2. `AYI-FUN-650.2` Exit code 1 if any gate error, 0 otherwise; warnings never change the exit code.
- **Verification**: test
- **Source**: docs/testing-strategy.md v1

### AYI-FUN-660 — Badge data
- **Status**: draft
- **Priority**: could
- **Parent**: AYI-FUN-600
- **Statement**: `ayintegrity report --badges DIR` SHALL write, besides the report, one small JSON
  file per figure in the shields.io «endpoint» format, so that a README can show the figures of
  the last run without sending code or results to a third-party service.
- **Acceptance criteria**:
  1. `AYI-FUN-660.1` One file per coverage component (`coverage-<component>.json`): label
     «coverage <component>», message the percentage with one decimal, colour green when at or
     above the component's minimum, red below.
  2. `AYI-FUN-660.2` `requirements.json`: label «requirements», message the share of approved
     `must` requirements verified (as in the matrix), e.g. «97 % verified»; green at 100 %, yellow
     from 80 %, red below.
  3. `AYI-FUN-660.3` `gates.json`: label «ay-integrity», message «passing» (green) when the report
     has no gate error, otherwise «N errors» (red).
  4. `AYI-FUN-660.4` Files follow the schema of the shields.io endpoint (`schemaVersion` 1,
     `label`, `message`, `color`); the exit code is unchanged by `--badges`.
- **Verification**: test
- **Source**: owner request 2026-12-10 (badges of AyTranscriptor's README)
- **Notes**: the CI publishes DIR on a `badges` branch read by shields.io; only the figures leave
  the repository. Should the requirement share come from `trace` (matrix) rather than from
  `report`? Proposed: `report` reads the matrix it already uses.

