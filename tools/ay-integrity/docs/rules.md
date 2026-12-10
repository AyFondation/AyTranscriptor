<!-- version: 6 | path: tools/ay-integrity/docs/rules.md | project: AyFondation/ay-integrity -->
# Rule catalogue

Severity defaults shown; each rule can be set to `error`, `warning` or `off` in
`[tool.ayintegrity.rules]`. `R…` = contracts and graph (`ayintegrity check`), `T…` =
traceability and tests (`ayintegrity trace` / `report`).

## R — contracts, calls, layers

| Code | Default | Detects | Fix |
|---|---|---|---|
| `R001` | error | client function with no matching API operation | rename to the `operationId`, or add the route |
| `R002` | error | HTTP call or `/api/` literal outside the API client module | move the call into the client |
| `R003` | error | client method / path params / query / body differ from the operation | align the client with `contracts.js` |
| `R004` | warning | API operation without client function | add the client function, or allow-list the route |
| `R010` | error | UI type error (`tsc --checkJs`): unknown field, missing required field, wrong type, unchecked `null` | fix the UI code or the JSDoc annotation |
| `R011` | error | committed `openapi.json` / `contracts.js` out of date | run `ayintegrity contracts` and commit |
| `R020` | error | import against the declared layer order | move the code to the right layer or invert the dependency |
| `R030` | error | functional test: HTTP request or response not matching the contract | fix the side that is wrong (UI or server) |

## T — traceability, tests, coverage

| Code | Default | Detects | Fix |
|---|---|---|---|
| `T001` | error | reference to an unknown requirement or criterion id | fix the id (typo) or write the requirement |
| `T002` | warning | reference to a `deprecated` requirement | remove or update the reference |
| `T003` | error | malformed requirement: duplicate id, missing field, bad status/priority, unknown parent | fix the requirement block |
| `T010` | error | `approved` requirement with no implementing code | implement it, or set status back to `draft` |
| `T011` | error | `approved` criterion (Verification `test`) with no test | write the test |
| `T012` | error | test of a criterion fails | fix code or test |
| `T013` | error | `approved` top-level functional requirement with no `functional` test | add the end-to-end scenario |
| `T020` | error | public function, class or file without requirement reference (orphan) | add the reference, or remove the code if nothing asks for it |
| `T021` | warning | a path of `trace.code_paths` holds no file whose references the tool can read (unknown file kind) | add its name to `trace.header_files` if it has a `#` header, or remove the path |
| `T030` | error | unproven trace: test claims `X.n` but executes no code referencing `X` (requirements with `Verification: test` only; tests marked `static` are not judged) | test the right code, or fix the code references; a test that only inspects files is marked `static` |
| `T031` | warning | incidental coverage: code of `X` executed only by tests of other requirements; inherited references (file, class) form one group — a test of any of them suffices | add a test of `X` |
| `T040` | error | component coverage (lines + branches) below threshold | add relevant tests (see report), not filler |
| `T041` | error | test without exactly one level marker or without `req` marker | add the markers |
| `T050` | error | `trace --check`: committed traceability matrix differs from a fresh one | run `ayintegrity trace` and commit the matrix |
| `T060` | warning | `mutation`: a mutant survived the tests, or no test runs its code (error when `mutation.blocking`) | add or sharpen the assertions of the mutated function's requirement |
