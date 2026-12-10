<!-- version: 1 | path: tools/ay-integrity/docs/approach.md | project: AyFondation/ay-integrity -->
# Approach

## Goal

Answer, at any time and automatically, four questions:

1. **Is everything that was asked built?** — each requirement has code that implements it.
2. **Is everything that was built asked for?** — no code without a requirement.
3. **Is it proven?** — each acceptance criterion has a test that passes *and actually executes*
   the code implementing it.
4. **Does it fit together?** — the UI calls what the server exposes, with the right parameters
   and fields; the layers depend on each other in the allowed direction only.

## Principles

1. **One source per fact, everything else generated.**
   Requirements live in `requirements/`; data shapes live in the server models; the OpenAPI
   contract, the JS contracts, the graph and the traceability matrix are generated from them.
   Nothing is described twice by hand.
2. **References sit next to the code.**
   A function says which requirements it implements (docstring / JSDoc); a test says which
   acceptance criteria it proves (pytest marker). No central mapping file to keep in sync.
3. **Facts are extracted, not declared.**
   Calls, routes, signatures and model attributes are read from the code (AST, tree-sitter,
   framework introspection); only the requirement references are written by people.
4. **Coverage must be relevant.**
   A line counts as verified for requirement X only if a test of X executes it. Global
   percentages are a floor (gates), not the goal.
5. **Deterministic checks over instructions.**
   Whatever can be checked by a tool is checked by a tool (`check`, `trace`, `report`, CI,
   hooks); written instructions only cover what tools cannot decide.

## The chain

```
requirements/*.md ──(ids)──┐
                           ▼
UI handler ── api client ── HTTP route ── service ── pipeline ── adapter
   @requirements             Requirements:  (docstrings)            │
        │                        │                                   ▼
        └──── contracts.js ◄── openapi.json ◄── server models (pydantic)
                           ▲
tests ── @pytest.mark.req("TR-FUN-480.1") ── per-test coverage
```

- `ayintegrity contracts` generates `openapi.json` and `contracts.js` from the server models.
- `ayintegrity check` verifies contracts, client ↔ route signatures, UI types (`tsc --checkJs`),
  layers and requirement references (static, seconds).
- `pytest` runs the tests; the plugin records which test executes which code and which
  criteria each test claims; functional tests also validate every HTTP exchange against the
  contract.
- `ayintegrity trace` and `ayintegrity report` combine everything: requirement coverage,
  unproven traces, incidental coverage, coverage gates.
- `ayintegrity graph` draws the system and the workflow of each requirement.

## Development loop (per requirement)

1. Requirement written and `approved` (see [requirements-format.md](requirements-format.md)).
2. Code written with `Requirements:` references; models first if the API changes.
3. `ayintegrity contracts` then `ayintegrity check` — green.
4. Tests written per acceptance criterion, at the right level
   (see [testing-strategy.md](testing-strategy.md)).
5. `pytest`, `ayintegrity trace`, `ayintegrity report` — green; the requirement shows ✅ in
   `TRACEABILITY.md`.

## What stays project-specific

The configuration section, the requirements themselves, the references in code and tests, and
the project's architecture layers. Everything else is the tool.
