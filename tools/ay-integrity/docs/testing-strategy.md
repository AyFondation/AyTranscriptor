<!-- version: 6 | path: tools/ay-integrity/docs/testing-strategy.md | project: AyFondation/ay-integrity -->
# Testing strategy

## Principle

A test exists to **prove an acceptance criterion**. Coverage thresholds are a safety floor; the
real measure is: every criterion proven, by a test that executes the code that implements it.

## Levels

| Marker | Scope | Typical tools | Must |
|---|---|---|---|
| `unit` | one function or class, pure logic, no I/O beyond a temp dir | pytest, hypothesis; UI logic run in the browser | be fast (< 100 ms) and deterministic |
| `integration` | the server application in-process (HTTP → services → storage), real system tools on tiny generated inputs, heavy components replaced by fakes | pytest, httpx ASGI transport | cover every documented response of every route (success and each error status) |
| `functional` | a user scenario end to end through the product's own interface: browser → server → pipeline for a web application (fakes for heavy models), the command line for a tool | pytest-playwright; the CLI entry point | exist for every approved top-level functional requirement |

Optional, outside gates: `slow` / `models` markers for tests with real heavy dependencies
(e.g. ML models) run on demand, declared by the project in its own pytest configuration.

Each test carries **exactly one level marker** and **at least one `req` marker** (`T041`).
A test that inspects files instead of running product code (layout, configuration files,
"only `config.py` reads `os.environ`") also carries `static`: `T030` does not judge it, and the
report lists it under *Static tests*.

## Designing tests from requirements

For each acceptance criterion:

1. Choose the lowest level that can observe it. Pure rules (splitting, merging, formatting) →
   `unit`; API behaviour, status codes, persistence → `integration`; what the user sees and
   does → `functional`.
2. Name the test after the behaviour: `test_merge_keeps_every_word`.
3. Assert the observable outcome stated in the criterion — not internal calls.
4. Prefer **properties** for rules on data (hypothesis): "a merge never loses a word",
   "timestamps stay ordered", "export then import gives the same transcript".
5. One functional scenario per top-level functional requirement, walking its main path; error
   paths at integration level.

## Making the code testable

- Heavy or external components (ML models, external services) sit behind interfaces
  (`typing.Protocol`) with deterministic fakes; fakes are injected by the application factory
  in tests only — never selected by a production setting.
- Pure logic is kept out of I/O and UI code so it can be unit-tested.
- The UI is split into ES modules; pure logic modules are tested directly in the browser.

## Relevance checks (`ayintegrity report`)

Inputs: per-test coverage (Python: coverage.py contexts; JS: V8 precise coverage collected by
the pytest plugin through Playwright/CDP), the graph, the `req` markers, test results.

| Rule | Detects |
|---|---|
| `T011` | approved criterion with `Verification: test` but no test |
| `T012` | criterion whose tests fail |
| `T013` | approved top-level functional requirement without `functional` test |
| `T030` | unproven trace: the test claims `X.n` but executes no code referencing `X` (requirements verified by `test` only; `static` tests excepted) |
| `T031` | incidental coverage: code referencing `X` executed only by tests of other requirements (inherited file or class references count as a group: one owning test suffices) |
| `T040` | component coverage below its threshold (lines + branches, per component) |

Per-requirement report: criteria → tests (level, result) → code nodes → covered by own tests /
incidentally / not at all.

## Browser tests: JavaScript coverage and runtime contract (R030)

Every test using a `page` fixture (pytest-playwright's, or the project's own) gets the plugin's
autouse fixture `ayintegrity_browser`:

- **JavaScript coverage** (Chromium only, through CDP): V8 block coverage of the scripts the
  page ran, attributed to the `.js` / `.mjs` files of the component paths by URL (`file://`
  path, or an `http(s)://` path the file's project path ends with); other scripts are ignored.
  Executed lines join the test's lines (`T030` / `T031` link them to the JavaScript functions);
  once a browser test ran, every UI file counts in its component's coverage (`T040`), a file
  no page loaded being fully uncovered. Lines only, no branches.
- Chromium drops the coverage of a document when the page navigates elsewhere unless it is
  launched with `ayintegrity.pytest_plugin.CHROMIUM_ARGS` — add them to the launch arguments
  (pytest-playwright: override `browser_type_launch_args` in the project's `conftest.py`).
  A single-page UI does not need them.
- **Runtime contract (R030)**, when `contracts.openapi_file` is set: every exchange of the page
  with its own origin is checked against the committed document — an operation for the method
  and path (requests under the API prefix only, the leading segments shared by all operation
  paths), a documented status, JSON request and response bodies matching their schemas (types,
  required fields, enums; value constraints such as `minimum` or `pattern` are not checked).
  A mismatch fails the test: `R030 <operation> response 200 $.total: expected integer, got
  string`. Other origins are not validated; non-JSON bodies (audio, event streams) neither.

## Mutation testing (non-blocking)

`ayintegrity mutation` runs `mutmut` (extra `mutation`) on `mutation.paths`: small code
mutations must make at least one test fail. It works in a temporary copy of the project, with
a generated `[tool.mutmut]` section (the project must not have its own); the whole project is
copied beside the mutants, so tests can read data files, a served UI or files they inspect.
mutmut first runs every test on the unmutated code: they must all pass. Each mutant that
survives, or whose code no test runs, is a `T060` finding — file, line, mutation, requirements
of the mutated function — and the mutants are grouped per requirement. Not a gate (slow; a
warning unless `mutation.blocking = true`): run on demand or nightly to find weak assertions.

## Gates (CI and before delivery)

1. `ayintegrity check` — green.
2. `pytest` — green.
3. `ayintegrity trace` — no error (`T0xx`).
4. `ayintegrity report` — no error, thresholds met.
