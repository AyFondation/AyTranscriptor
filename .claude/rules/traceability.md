---
paths:
  - "app/**"
  - "tests/conftest.py"
  - "tests/helpers.py"
  - "tests/**"
---
<!-- version: 4 | path: tools/ay-integrity/claude/rules/traceability.md | project: AyFondation/ay-integrity
     Installed by `ayintegrity init` into .claude/rules/ (paths filled from the configuration). -->

# Traceability in code and tests

- File header: `requirements: <IDs>` next to `version:` and `path:`.
- Python public function / class: docstring line `Requirements: <IDs>`.
- JavaScript exported function: one JSDoc block right before it, holding `@requirements <IDs>`
  and its types (`@param`, `@returns`) — `tsc` reads only the last block before a function.
- Private helpers inherit the file's references.
- Code references requirements (`XX-FUN-480`); tests reference acceptance criteria
  (`@pytest.mark.req("XX-FUN-480.1")`) plus exactly one level marker
  (`unit` / `integration` / `functional`).
- A test that only inspects files (layout, configuration) and runs no product code also
  carries `@pytest.mark.static` (not judged by `T030`).
- Generated contracts (`openapi.json`, `contracts.js`) are never edited by hand:
  `ayintegrity contracts`.
- UI HTTP calls only through the API client module.
- Behaviour changes follow the `traceable-dev` skill; finish with
  `ayintegrity check`, `pytest`, `ayintegrity trace`, `ayintegrity report` green.
