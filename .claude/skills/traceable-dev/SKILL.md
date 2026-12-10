---
name: traceable-dev
description: Implement or change behaviour traced to approved requirements, end to end — data models, API routes, server logic, UI, generated contracts, tests per acceptance criterion, and the integrity gates (ayintegrity check / trace / report). Use for any code change that adds or alters behaviour in the application or its tests.
argument-hint: "<requirement id(s)>"
---
<!-- version: 2 | path: tools/ay-integrity/claude/skills/traceable-dev/SKILL.md | project: AyFondation/ay-integrity
     Installed by `ayintegrity init` into .claude/skills/traceable-dev/ — edit the source, not the copy. -->

# Traceable development

Background: `ayintegrity docs approach`, `… contracts-and-graph`, `… testing-strategy`,
`… rules` (rule codes and fixes).

## 0. Preconditions

- The requirements to implement exist and are `approved`. If not: stop, draft them with the
  `requirements` skill and ask the owner to approve.
- Project working rules (CLAUDE.md) still apply, e.g. plan validation before new files.

## 1. Understand

- Read the requirements and their acceptance criteria (and parents).
- `ayintegrity graph --req <ID>` — see what already implements the area, from UI handler to models.
- Identify the layers touched and the contract changes (models, routes).

## 2. Plan (present it when files are created)

| Criterion | Test level | Test name | Code touched (layer) |
|---|---|---|---|

Lowest level that can observe each criterion; one `functional` scenario per top-level
functional requirement.

## 3. Contracts first (if data or routes change)

1. Change the server models / routes.
2. `ayintegrity contracts` → regenerated `openapi.json` and `contracts.js`; never edit them by hand.

## 4. Implement, layer by layer

- Every public function/class: docstring line `Requirements: <IDs>`; every file header:
  `requirements: <IDs>`. JS: `@requirements <IDs>`. Reference requirements, not criteria.
- Respect the declared layers; heavy or external dependencies behind interfaces with fakes.
- UI: HTTP only through the API client module, every access statically checkable (route form
  through the shared helper, literal URL, or returned `/api/…` URL — `ayintegrity docs
  contracts-and-graph`); JSDoc types from `contracts.js`, in the same block as `@requirements`.
- No code without a requirement: if something needed has no requirement, ask the owner.

## 5. Static gate

`ayintegrity check` — fix every `R…` / `T00x` error at its cause. Never silence a rule
(`[tool.ayintegrity.rules]`, ignores, `# type: ignore`) without the owner's approval.

## 6. Tests

- One test per behaviour, markers: one level (`unit` / `integration` / `functional`) +
  `@pytest.mark.req("<ID>.<n>", …)`.
- Assert the observable outcome of the criterion; use properties (hypothesis) for data rules.
- Integration: every documented response of a touched route (success and errors).

## 7. Relevance gates

`pytest` → `ayintegrity trace` → `ayintegrity report`.
- `T030` unproven trace / `T031` incidental coverage: write or fix tests of *that* requirement.
- `T040` coverage below threshold: read the report to find which requirement lacks its own
  tests; never add assertion-free or filler tests to raise a percentage.

## 8. Deliver

Report: requirements now ✅ in `TRACEABILITY.md`, remaining gaps (⚠ / ❌) with reasons, files
created / modified.
