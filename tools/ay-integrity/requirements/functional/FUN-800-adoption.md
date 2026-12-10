<!-- version: 2 | path: tools/ay-integrity/requirements/functional/FUN-800-adoption.md | project: AyFondation/ay-integrity -->
# FUN-800 — Adoption: init, docs, Claude assets

### AYI-FUN-800 — Adoption
- **Status**: approved
- **Priority**: must
- **Statement**: A project SHALL be able to adopt ay-integrity with one command and keep its Claude
  Code assets in sync with the installed tool version.
- **Acceptance criteria**:
  1. `AYI-FUN-800.1` On an empty fixture project, `ayintegrity init --prefix XX` followed by
     `ayintegrity check` and `ayintegrity trace --format-only` exits 0.
- **Verification**: test
- **Source**: docs/adopting.md v1

### AYI-FUN-810 — init
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-800
- **Statement**: `ayintegrity init` SHALL create the configuration section, the requirements
  README, the Claude skills and rules, the CLAUDE.md block and the Makefile targets, without
  overwriting existing files unless `--force`.
- **Acceptance criteria**:
  1. `AYI-FUN-810.1` Every created file is listed; every skipped existing file is listed with the reason.
  2. `AYI-FUN-810.2` Placeholders (`{prefix}`, `{requirements_dir}`, `{code_glob}`, `{test_glob}`)
     are filled from the configuration.
  3. `AYI-FUN-810.3` The CLAUDE.md block is inserted between markers and replaced on later runs.
- **Verification**: test
- **Source**: docs/adopting.md v1

### AYI-FUN-820 — Update Claude assets
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-800
- **Statement**: `ayintegrity init --update-claude` SHALL refresh the installed skills, rules and
  CLAUDE.md block from the installed tool version, and SHALL warn about local edits it overwrites.
- **Acceptance criteria**:
  1. `AYI-FUN-820.1` Installed files carry the source version; a copy edited locally is detected
     (hash) and backed up before being replaced.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (skills versioned with the tool)

### AYI-FUN-830 — Documentation command
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-800
- **Statement**: `ayintegrity docs <topic>` SHALL print a document shipped inside the package;
  without topic, it SHALL list the topics.
- **Acceptance criteria**:
  1. `AYI-FUN-830.1` Topics: approach, requirements-format, contracts-and-graph,
     testing-strategy, rules, configuration, adopting.
  2. `AYI-FUN-830.2` `ayintegrity docs rules T030` prints only that rule's entry.
- **Verification**: test
- **Source**: skills reference it (2026-12-03)

### AYI-FUN-840 — Command-line interface
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-FUN-800
- **Statement**: The CLI SHALL offer `init`, `contracts`, `check`, `trace`, `graph`, `report`,
  `mutation`, `docs`, with consistent options and exit codes.
- **Acceptance criteria**:
  1. `AYI-FUN-840.1` Exit codes: 0 no error, 1 gate errors found, 2 usage or configuration error.
  2. `AYI-FUN-840.2` Every finding prints `<code> <severity> <path>:<line> <message>`; `--json`
     gives the same findings as JSON.
  3. `AYI-FUN-840.3` `--help` documents every command and option.
- **Verification**: test
- **Source**: docs/approach.md v1
