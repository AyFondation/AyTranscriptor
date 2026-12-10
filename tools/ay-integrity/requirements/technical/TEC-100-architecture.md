<!-- version: 4 | path: tools/ay-integrity/requirements/technical/TEC-100-architecture.md | project: AyFondation/ay-integrity -->
# TEC-100 — Architecture

### AYI-TEC-100 — Architecture
- **Status**: approved
- **Priority**: must
- **Statement**: The tool SHALL be a Python package with a technology-neutral core and pluggable
  extractors, that reads adopting projects without importing their code into its own process.
- **Acceptance criteria**:
  1. `AYI-TEC-100.1` The core package imports no extractor-specific library (fastapi, pydantic,
     tree-sitter…) at import time (static analysis of the imports).
- **Verification**: analysis
- **Source**: conversation 2026-12-03 (genericity); verification `analysis` owner decision 2026-12-03

### AYI-TEC-110 — Package layout
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-100
- **Statement**: The package SHALL be organised in layers `cli → commands → (trace, contracts,
  graph, report, architecture) → core (model, config, requirements, findings) → extractors`,
  checked by the tool itself (`AYI-FUN-700`).
- **Acceptance criteria**:
  1. `AYI-TEC-110.1` `ayintegrity check` on the tool's own repository reports no `R020`.
- **Verification**: test
- **Source**: proposal; `architecture` layer added: owner decision 2026-12-03

### AYI-TEC-120 — Extractor plugins
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-100
- **Statement**: Extractors SHALL be discovered through the entry-point group
  `ayintegrity.extractors` and implement a common interface returning nodes, edges and references.
- **Acceptance criteria**:
  1. `AYI-TEC-120.1` A test extractor registered by a fixture package is discovered and its nodes
     appear in the graph.
  2. `AYI-TEC-120.2` An unknown extractor name in the configuration is a configuration error (exit 2).
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1

### AYI-TEC-130 — Isolation from project code
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-100
- **Statement**: Static extraction SHALL parse source files without executing them; the only
  executions of project code SHALL be OpenAPI generation (`AYI-FUN-410`) and the test run, each
  in the project's own interpreter.
- **Acceptance criteria**:
  1. `AYI-TEC-130.1` A fixture module with side effects at import (writes a file) is extracted
     without the side effect happening.
- **Verification**: test
- **Source**: conversation 2026-12-03 ("the tool never imports project code")

### AYI-TEC-140 — Graph model
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-100
- **Statement**: The graph SHALL use the node and edge kinds of `docs/contracts-and-graph.md`, with
  stable node ids derived from qualified names, and a schema version.
- **Acceptance criteria**:
  1. `AYI-TEC-140.1` Node ids do not change when unrelated code changes (id = kind + qualified name).
  2. `AYI-TEC-140.2` `graph.json` contains `schema_version`; loading a newer major version fails clearly.
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1

### AYI-TEC-150 — Findings
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-100
- **Statement**: Every check SHALL produce findings with rule code, severity, location and message
  through one shared model, so that all commands print, filter and serialise them identically.
- **Acceptance criteria**:
  1. `AYI-TEC-150.1` Findings are sorted by path, line, code; duplicates are removed.
- **Verification**: test
- **Source**: proposal

### AYI-TEC-160 — Performance
- **Status**: approved
- **Priority**: should
- **Parent**: AYI-TEC-100
- **Statement**: Static commands SHOULD be fast enough to run on every save.
- **Acceptance criteria**:
  1. `AYI-TEC-160.1` `ayintegrity check` (without `tsc`) and `trace --format-only` take less than
     5 s on a project of 20 000 lines.
- **Verification**: analysis
- **Source**: proposal (hooks on file save)
