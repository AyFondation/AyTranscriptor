<!-- version: 6 | path: tools/ay-integrity/requirements/technical/TEC-400-distribution.md | project: AyFondation/ay-integrity -->
# TEC-400 — Distribution and compatibility

### AYI-TEC-400 — Distribution
- **Status**: approved
- **Priority**: must
- **Statement**: The tool SHALL be an installable package with its own `pyproject.toml`, versioned
  with semantic versioning, installable in editable mode from `tools/ay-integrity/` now and from
  its own git repository after extraction.
- **Acceptance criteria**:
  1. `AYI-TEC-400.1` `pip install -e tools/ay-integrity` provides the `ayintegrity` command and the
     pytest plugin (entry point `pytest11`).
  2. `AYI-TEC-400.2` The package has no import from the adopting project's packages (static
     analysis of the imports).
- **Verification**: analysis
- **Source**: owner decision 2026-12-03 (location `tools/ay-integrity/`; verification `analysis`)

### AYI-TEC-410 — Optional dependencies
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-400
- **Statement**: Stack-specific dependencies SHALL be optional extras: `fastapi` (introspection),
  `js` (tree-sitter), `layers` (import-linter), `mutation` (mutmut). SVG graphs use the
  Graphviz `dot` executable when present (no Python binding, no extra).
- **Acceptance criteria**:
  1. `AYI-TEC-410.1` With only the base install, `trace --format-only` works; a command needing a
     missing extra exits 2 naming the extra to install.
- **Verification**: test
- **Source**: conversation 2026-12-03 (projects without JS UI); no `graph` extra: owner decision 2026-12-03

### AYI-TEC-420 — Python versions
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-400
- **Statement**: The tool SHALL support Python 3.12 and later.
- **Acceptance criteria**:
  1. `AYI-TEC-420.1` CI runs the tool's tests on 3.12 and 3.13.
- **Verification**: test
- **Source**: proposal (`tomllib`, typing features)

### AYI-TEC-430 — Packaged assets
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-400
- **Statement**: Documents, Claude assets, JSON schemas and templates SHALL be shipped inside the
  package and read through `importlib.resources`.
- **Acceptance criteria**:
  1. `AYI-TEC-430.1` From a wheel install (not editable), `ayintegrity docs` and `init` work.
- **Verification**: test
- **Source**: `AYI-FUN-830`

### AYI-TEC-440 — Licence
- **Status**: approved
- **Priority**: must
- **Parent**: AYI-TEC-400
- **Statement**: The tool SHALL be free software under the GNU General Public License version 3,
  declared in its repository folder and in its package metadata.
- **Acceptance criteria**:
  1. `AYI-TEC-440.1` `tools/ay-integrity/LICENSE` holds the unmodified text of the GNU GPL
     version 3, and `pyproject.toml` declares the SPDX licence expression `GPL-3.0-or-later`.
  2. `AYI-TEC-440.2` The built wheel carries the licence expression in its metadata and the
     `LICENSE` file.
- **Verification**: test
- **Source**: owner decision 2026-12-08 ("ok pour GPLv3"; post-mortem J58: `coverage` is
  Apache-2.0, which rules out GPL-2.0-only)
- **Notes**: «GPL-3.0-or-later» chosen by the owner (2026-12-08), as for `TR-TEC-800`.
  Projects that only use the tool for their checks (development dependency, not shipped with
  their product) are not bound by its licence.
