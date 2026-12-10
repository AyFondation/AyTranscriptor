<!-- version: 2 | path: tools/ay-integrity/requirements/functional/FUN-700-layers.md | project: AyFondation/ay-integrity -->
# FUN-700 — Architecture layers

### AYI-FUN-700 — Architecture layers
- **Status**: approved
- **Priority**: must
- **Statement**: `ayintegrity check` SHALL verify that imports respect the layer order declared in
  the configuration and report violations as `R020`.
- **Acceptance criteria**:
  1. `AYI-FUN-700.1` An import from a lower layer to a higher one is reported with importer,
     imported module and line; allowed imports are not reported.
  2. `AYI-FUN-700.2` The import-linter contract is generated from `[tool.ayintegrity.layers]`;
     no separate import-linter configuration is needed in the project.
- **Verification**: test
- **Source**: docs/contracts-and-graph.md v1
