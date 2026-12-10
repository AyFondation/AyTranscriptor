<!-- version: 32 | path: .claude/postmortem/integrity-journal.md | project: AyFondation/AyTranscriptor
     Description: journal of the problems met while building and applying ay-integrity and its
     method (requirements → references → tests per criterion → gates). Raw material for a
     post-mortem: is the approach worth it, how to use it, how to structure it differently.
     Claude appends an entry for every problem met, when it happens (owner request 2026-12-03).
     Entries before J17 were reconstructed from the session notes of increments 0c–0f. -->

# ay-integrity approach — problem journal

## Categories

| Code | Meaning |
|---|---|
| TOOL | defect or gap of ay-integrity itself |
| METHOD | friction between the method (rules, gates, granularity) and real work |
| REQ | requirement missing, ambiguous, or drifting from the implementation |
| ENV | environment, permissions, dependencies, container |
| AGENT | mistake made by Claude |
| PROCESS | cost of the workflow itself (round-trips, ordering of work) |

Each entry: phase · category · symptom · cause · impact · resolution · improvement lead.

## Entries

### J01 — pytest-playwright breaks nested pytest runs
0c · ENV · Plugin tests (pytester) failed with soft-assertion errors · pytest-playwright loaded
inside nested runs · ~1 debugging cycle · `-p no:playwright` in nested runs · Isolate the
plugin's own test runs from the host project's pytest plugins by default.

### J02 — Coverage of the plugin itself dropped to 85 %
0c · TOOL · Tool coverage fell after the plugin was installed · the plugin imported the core
before pytest-cov started measuring · 1 cycle · lazy imports + `trylast` hook · A pytest
plugin must import nothing heavy at load time: make it a written rule of the tool.

### J03 — Installing test dependencies refused
0d, 0e · ENV/PROCESS · `pip install` refused by the permission classifier · agent may not
install packages · each new dependency costs a devcontainer rebuild by the owner (2 rebuilds) ·
dependencies declared in pyproject extras · Anticipate the tool's dependencies per increment
in one batch; document them as prerequisites up front.

### J04 — Shell editing commands refused
0c–phase 1 · ENV · `sed -i`, `rm -rf` combined with other commands refused · permission
classifier · small, recurring · Python scripts / Edit tool, `find -delete` · None needed;
known constraint.

### J05 — Test depending on a later increment
0d · PROCESS · The documented configuration example failed (extractors of increment 0e) ·
documentation written for the final state, code built incrementally · temporary monkeypatch,
removed in 0e · Docs-as-tests are good, but mark examples with the increment they need.

### J06 — Workflow view under-specified
0d · REQ · The view of a requirement hid a helper it calls · the requirement did not say which
neighbours a view shows · 1 cycle + owner decision · "direct callees" added · Specify views
with an example graph in the requirement.

### J07 — Framework internals needed to list routes
0e · TOOL · FastAPI 0.138 included routers hid their routes · new internal `_IncludedRouter` ·
1 cycle · `effective_route_contexts()` · Introspection of frameworks is fragile: pin and test
against supported versions; prefer the OpenAPI document as the source.

### J08 — Code and documentation drifted (node kind)
0e · TOOL/REQ · Node kind `route` in code, `http_route` in the doc (AYI-TEC-140) · written in
different sessions · rename late · A schema test against the documented vocabulary from the start.

### J09 — No public API in import-linter
0e · TOOL · Programmatic contracts need an internal registry (`importlinter.domain.contract`) ·
library only designed for its CLI and config file · risk on upgrades · used the internal
registry in a subprocess · Alternative: generate a temporary `.importlinter` file and run the
CLI; decide which is less fragile.

### J10 — Bug found by a manual check, not by the tests
0e · METHOD · `Violation` not sortable: crashed on the first real multi-violation case · tests
written after the code covered only single violations · caught by a manual sanity run ·
dataclass `order=True` · Write the criterion tests before the code (the method says so; it was
not applied strictly).

### J11 — Black-box tests in a subprocess trip T030
0e, 0f, phase 1 · METHOD · Tests running the CLI or the wheel in a subprocess reported "claims
X but executes no code of it" · per-test coverage is only collected in-process · each time the
test was restructured to also run in-process (layers 410.1, wheel 430.1, direct run 610.1) ·
Either collect coverage in subprocesses (coverage `patch = subprocess`) or let T030 accept
explicitly black-box tests. Today the rule pushes towards in-process tests, i.e. away from
true end-to-end tests.

### J12 — T030 caught a test that tested nothing of the code (positive)
0e · METHOD · `tsc` tests read the committed `contracts.js` without running the generator · T030
flagged them · tests now generate the module · Keep: this is the rule doing its job.

### J13 — Golden fixture deleted by the agent
0e · AGENT/ENV · `tests/fixtures/basic/requirements/TRACEABILITY.md` deleted as "test
pollution"; it is the expected matrix · generated and golden files look the same; no git
repository visible from the container (no safety net) · restored from pytest temp copies (126
identical) · Mark golden files explicitly (name or header); make the repository's git visible
in the devcontainer.

### J14 — Structure requirement out of date
0e · REQ · AYI-TEC-110 listed the layers without the new `architecture` package · structural
requirements describe the implementation and drift with it · owner amendment · Keep structural
requirements short and let the layers config be the single source.

### J15 — Template placeholders inside comments
0f · TOOL · Installed rules carried "(app/**/tests/** filled from config)" · placeholders also
substituted in a comment line; hidden while copies were installed by hand · fixed in the
sources (v2) · Test installed outputs for leftover / misplaced placeholders (now done).

### J16 — CLAUDE.md block duplicating the project text
phase 1 · METHOD · The tool's block repeats what the project CLAUDE.md already said ·
adoption after the fact · manual trimming · `init` could detect overlapping guidance, or the
block could be the only place for method rules.

### J17 — Skeleton never checked by its own gates
phase 1 · PROCESS · Pre-existing lint / format / mypy errors (S106, formatting, override type of
`settings_customise_sources`) · the skeleton was written before the gates ran ("tests never
run") · fixed · Run the gates from the first commit, even with a small tool.

### J18 — Generated contracts flagged as unreferenced code (T020)
phase 1 · TOOL · `app/ui/js/contracts.js` reported "file without requirement reference" · the
generator does not mark its output and `trace` does not know it · `trace.exclude` in the project
· The tool should exclude its own generated files automatically (it knows `js_contracts`).

### J19 — Static tests cannot satisfy T030
phase 1 · METHOD · Tests reading files (only `config.py` reads `os.environ`, `.gitignore` /
`.dockerignore` / Claude deny rule, `/srv/secrets` paths) report T030 · `Verification` is set per
requirement, not per criterion; TR-TEC-300 and TR-TEC-330 mix executable and static criteria ·
3 T030 left open (owner decision pending) · Options: verification per criterion, or a marker for
static tests that T030 accepts.

### J20 — Requirements implemented by test infrastructure
phase 1 · METHOD · TR-TEC-340 (test isolation) is implemented in `tests/conftest.py` and
`tests/helpers.py`, outside the code paths · the tool assumes requirements are implemented by
product code · added those files to `code_paths` and to coverage sources · Decide whether
test-infrastructure requirements are code requirements, or verified by analysis.

### J21 — Code without a criterion
phase 1 · REQ · A skeleton test (storage directories created at start-up) matched no criterion
· skeleton written before the requirements · criterion TR-TEC-290.4 added (owner) · Expected
when adopting existing code: the adoption guide could list this as a step.

### J22 — Gate unusable until features exist
phase 1 · METHOD · `trace` reports 363 errors (107 T010, 256 T011) for features not built yet;
matrix 6 % verified · enforcement by priority makes every approved `must` count from day one ·
gate limited to `trace --format-only` + `check` meanwhile · Enforce by target / milestone
(open question AYI-TEC-230), otherwise the main gate stays red and is ignored.

### J23 — Prototype UI cannot be traced honestly
phase 1 · METHOD · `index.html` is a validated prototype showing many screens, not wired to the
API · referencing the FUN requirements would show them as implemented · referenced
TR-TEC-280 only · The method has no notion of "prototype" vs "implementation"; a status or
marker for exploratory code could help.

### J24 — References adjusted to satisfy the gates
0c–0f · METHOD · Several T031 / T030 were fixed by moving or narrowing `Requirements:` lines
(e.g. `contracts_configured` → AYI-FUN-430, `Index.resolve` → AYI-FUN-520 only) · references
are free text checked against coverage · risk that references follow the tool rather than the
truth · Review a sample of these changes in the post-mortem: were they corrections or gaming?

### J25 — Expected values written from observed output
0d–0e · METHOD · Several assertions were corrected after reading the actual output (module
names, Mermaid ids, R011 line) · tests written after the code · risk of tautological tests ·
Write expectations from the requirement first; diff against output only to find the bug.

### J26 — Round-trips per increment
0c–phase 1 · PROCESS · Each increment: plan → owner validation → implementation → report → state
diff → validation (2–3 owner interventions per increment, plus rebuilds) · rules "plan before new
files", "diff before SESSION-STATE" · good control, real cost · Measure in the post-mortem:
which validations changed something.

### J27 — Coverage under-measured without pytest-cov (false T040)
2a · TOOL · On Transcripteur, plain `pytest` gave 44 % for the server component (96 % with
`--cov`): module-level lines of `config.py` / `main.py` missing · the project's conftest imports
the application before the plugin started its own coverage — a side effect of the J02 fix
(`trylast`) · would have made T040 fail on any project running pytest without `--cov`; the
tool's fixture never had a conftest importing the measured code, so its own tests were green ·
hook made a `hookwrapper` that starts measuring before the conftests (pytest-cov still used when
`--cov` is given); regression test with a conftest importing the code · Fixtures should mirror
real project shapes (conftest importing the app); compare the tool's numbers with a reference
(pytest-cov) once per project. Remaining limit: without `--cov`, the tool's own core is
imported before its own measurement starts (matters only when measuring ay-integrity itself).

### J28 — `static` marker (resolution of J19)
2a · METHOD · AYI-FUN-620.2: tests marked `static` are not judged by T030 and are listed in the
report · resolves the 3 T030 of Transcripteur · new risk: `static` can be used to silence T030
on a test that should run code · the report lists every static test so a reviewer can check;
a T030 on the new plugin test was a real missing reference (`AYI-FUN-620` on the recording code)
· Post-mortem: count `static` tests over time; many of them would mean the method is being
bypassed.

### J29 — Approved deployment requirements changed by the owner
2a · REQ · Owner changed his mind: models and libraries baked into the Docker image (managed by
configuration) instead of a shared `/models` volume, and a SBOM-like view of all versions in the
UI · TR-TEC-620.3 / 620.1, TR-TEC-410, TR-TEC-350, TR-TEC-630 were approved with the opposite
choice · deprecations + new ids to write, impacts listed with `trace --req` · Normal life of
requirements; the cost is low because no code implements them yet — a point in favour of
writing requirements first.

### J30 — Identifier scheme too small for new topics
2a · METHOD · Two new functional topics (choose the model, "about" / SBOM) found no area: `NNN`
allows 9 areas per type (all taken in FUN) and 9 requirements per area with steps of 10 (TEC-100
is full) · fixed-width ids chosen for readability · requirements placed in the closest existing
areas (FUN-200, FUN-900, TEC-300, TEC-600) with a note · Allow 4-digit areas or sub-areas, or let
areas be split into files without renumbering.

### J31 — No way to say "replaces" without a T002 warning
2a · TOOL/METHOD · A new requirement mentioning the deprecated one it replaces triggers `T002`
(reference to a deprecated requirement), backticks or not · the format has no `Replaces` /
`Replaced by` field · link kept one way only (Notes of the deprecated requirement) · Add a
`Replaced by` field, understood by the tool and shown in the matrix.

### J32 — Devcontainer rebuild without effect
2a · ENV · After "rebuild done", the 2a dependencies (tree-sitter, mutmut, hypothesis) were not
installed; the environment dated from 15:21, the dependencies were declared at 16:06 · rebuild
from cache or session still in the previous container (unknown) · one more owner round-trip ·
asked for "Rebuild Without Cache" · A `make check-env` target (or a test) checking that every
declared test extra is installed, run right after each rebuild.

### J33 — A cached function is invisible to per-test coverage (false T031)
2b · TOOL/METHOD · `js_syntax._parser` (`functools.cache`) was reported "executed only by tests of
other requirements": its body runs once per process, in whichever test parses JavaScript first ·
per-test attribution assumes a function's body runs in every test that uses it · would make
T030/T031 depend on test order · cache removed (parser creation is cheap) · Document it as a
rule ("no memoised functions in traced code, or reference them with the caller's
requirements"), or let T031 ignore functions whose body ran once in the whole run.

### J34 — `pytest --cov` crashed when combining subprocess data
2b · ENV/TOOL · INTERNALERROR "Can't combine statement coverage data with branch data" on the
tool's own suite, also without the 2b tests · pytest-cov 5 passes its configuration to
subprocesses only from a `.coveragerc`: the subprocesses the tool starts (OpenAPI loader,
import-linter) measured without `branch`; probably exposed by the rebuilt environment (coverage
7.18 ships an `a1_coverage.pth` hook) · one investigation cycle · `--cov-config=pyproject.toml`
in the tool's `addopts` · `ayintegrity init` could add this option to adopting projects; a
`check-env` target (J32) would catch environment drifts right after a rebuild.

### J35 — The requirement did not say how a client request is recognised
2b · REQ/METHOD · AYI-FUN-440.3 lists what R003 compares (method, path parameters, query, body)
but not how these are read from JavaScript · a static check needs a statically readable
convention · Claude chose two forms (`call(ROUTES.<id>, {path, query, body})` and a literal
`fetch` / `EventSource` URL) and documented them in contracts-and-graph.md, without owner
validation · Conventions that shape the code of the adopting project are design decisions:
they belong in the requirement (or an approved design note), not only in the docs.

### J36 — Default operationIds make "one client function per operationId" impractical
2b · REQ · FastAPI generates ids such as `get_item_api_items__item_id__get`; R001 requires client
functions with these names · the fixture keeps them (renaming would touch several tests) ·
none yet; Transcripteur will need explicit `operation_id`s (or a `generate_unique_id_function`)
before its client is written · Make this a requirement of the adopting project (phase 3), or let
R001 map names through a configurable rule.

### J37 — `check` writes `.ayintegrity/routes.json`
2b · TOOL/AGENT · Running `check` directly in the fixture directory (sanity run by Claude) left
`.ayintegrity/routes.json` and `__pycache__` in the committed fixture; removed · `contracts
--check` refreshes the recorded routes (cache, not committed) although the docs say it "writes
nothing" · Either document the cache write or skip it in check mode; agent side: never run the
tool inside a fixture, always on a copy (as the tests do).

### J38 — Views extended beyond the letter of the criterion
2b · METHOD · AYI-FUN-550.2 says "paths between them down to models"; the docs promise views
"from UI handler down to models" · Claude made `requests` / `handles` count as paths and added
the UI handlers calling a shown node, following the docs · docs and requirement say different
things; the code follows the more detailed one · Align the criterion with the docs (owner) —
another case of detail living in docs rather than in requirements (J35).

### J39 — An owner decision on a requirement still costs an approval round trip
2b · REQ/METHOD · The owner decided J36 (explicit operationIds) and J38 (views from UI handlers)
in the same message · the rule "changed requirements are `draft`, only the owner approves"
sends AYI-FUN-550 and TR-TEC-750 back to `draft` although their content was decided by the
owner; Claude wrote the wording and the owner must approve it again · a second round trip per
decision · Possible improvement: an explicit "approve as worded" step in the requirements skill,
or Claude proposes the exact wording with the question so one answer settles both.

### Owner decisions 2026-12-04 (follow-up of J35–J38)
- J36: TR-TEC-750.4 (explicit camelCase `operation_id`) drafted, to approve.
- J37: docs corrected (`contracts --check` refreshes the route cache, never the contract files).
- J38: AYI-FUN-550.2 clarified (UI handlers and API requests in the views), to approve.
- J35 (2026-12-08): both forms written into AYI-FUN-440.5; Transcripteur uses the route
  form, literal URL only for EventSource (TR-TEC-750.5). Both drafts, to approve.

### J40 — TypeScript reads only the last JSDoc block before a function
2c · CONVENTION · The fixture had `/** @param … */` then `/** @requirements … */` before a
function: `tsc` ignored the first block (implicit `any`) while ay-integrity read the second ·
two tools read the same comments with different attachment rules · merged into one block
(`@requirements` + `@param`) · The UI convention should say "one JSDoc block per function,
holding `@requirements` and the types" (rule `ui.md`, skill traceable-dev).

### J41 — Compiler strictness chosen by Claude
2c · REQ/METHOD · AYI-FUN-450 says "check-only mode" and lists unknown fields; the docs list
unknown/missing fields, types and unchecked `null` · Claude generated `strict` (which also
requires a JSDoc type on every parameter) · stricter than the letter of the requirement; the
fixture UI had to be annotated (null guards, `@param`) · Owner to confirm `strict`, or relax
`noImplicitAny`; same pattern as J35/J38 (design detail decided in code/docs).

### Owner decisions 2026-12-08 (bis)
- AYI-FUN-440 approved with 440.6 (URL builders) and 440.7 (every access to the API in the
  client checked); TR-TEC-750 approved; `strict` confirmed (J41); J40 applied (rules + skill).

### J42 — Browser behaviour found only by probing
2d · TOOL/ENV · V8 coverage of a document is lost when the page navigates (Chromium
`RenderDocument`), block ranges appear only with `Debugger.enable`, response bodies are gone
after a navigation · nothing in the requirement or the docs anticipated it; found by four
throw-away probes · coverage kept only if the project launches Chromium with
`CHROMIUM_ARGS` (the tool cannot impose launch arguments) · Spikes on third-party runtime
behaviour belong before the requirement is approved; the requirement should name the limits
(Chromium only, single page or launch flag).

### J43 — The plugin's own code is invisible to the suite's coverage
2d · TOOL/TEST · The plugin is tested through in-process `pytester` runs; each inner run starts
its own coverage instance, which takes over the tracer: `pytest_plugin.py` shows 58 % although
its browser code runs in four tests · the tool's coverage gate (TEC-320, 2e) would judge it
wrongly; a pre-existing bug (`NoDataError` when no Python file is measured) surfaced only with a
JavaScript-only fixture · fixed the bug; coverage blind spot open · For 2e: let inner runs use the
outer coverage (or measure them as subprocesses with combined data); keep fixtures diverse.

### J44 — Design choices of 2d taken by Claude
2d · REQ/METHOD · Not in AYI-FUN-330/340: built-in schema check instead of `jsonschema` (no
dependency; value constraints `minimum`/`pattern`/`format` not checked); API prefix = leading
segments common to all operation paths (requests under it without an operation are R030);
unloaded UI files count as uncovered only when a browser test ran; JS coverage in lines, no
branches; request path and query parameters not validated at runtime · same pattern as
J35/J38/J41 · Owner to confirm, then write them into the requirements.

### J45 — A file header version not bumped
2c · AGENT · `tests/functional/test_cli_client.py` was edited in 2c but kept `version: 1` while
the report announced v2; caught in 2d when the next edit failed on the expected header ·
header versions depend on the agent's memory · Now that the project is a git repository, a
check (`check` rule or pre-commit) could require a version bump for every changed file.

### Owner decisions 2026-12-08 (ter)
- J44 choices accepted: written into AYI-FUN-330.3–.4 and 340.3–.4 (draft, to approve).

### J46 — mutmut is configured only through the working directory
2e · TOOL · mutmut 3 reads `[tool.mutmut]` from `pyproject.toml` (or `setup.cfg`) in the current
directory and has no option for paths; its results per mutant (file, line) are only in its
internal `.meta` files · `ayintegrity mutation` copies the project to a temporary directory,
appends a generated `[tool.mutmut]` section and reads `.meta` + `mutmut show` · a project with
its own `[tool.mutmut]` is refused; the `.meta` format may change with mutmut versions (pinned
`>=3`, tested end to end) · Watch mutmut releases; a version cap could be considered.
Also: disabling the ay-integrity plugin in mutmut runs broke `--strict-markers` (markers are
registered by the plugin) — the plugin stays on.

### J47 — A partial run overwrote the test-run file before it was read
2e · AGENT · Claude ran `pytest -k optional` after the full run, then read the per-file coverage
of `.ayintegrity/test-run.json` and concluded that two modules had 0 % — the file came from the
partial run · `report` refuses partial runs, but reading the raw file bypasses that guard ·
an investigation detour (probes of nested coverage) · Read coverage only through `report`, or
check `partial_reasons` first.

### J43 (follow-up)
- Unit tests with fake Playwright objects measure the plugin's browser code directly:
  `pytest_plugin.py` 55 % → 74 %; the tool's component 93.9 % (gate 90 %, AYI-TEC-320).


### Owner decisions 2026-12-08 (quater)
- AYI-FUN-330 and AYI-FUN-340 approved (J44 criteria); SESSION-STATE v14 applied; go 2f.

### J48 — mypy ran on the code only, the tests had type errors
2f · AGENT · Writing the CI with `mypy src tests` revealed 3 errors in two 2e test files (fake
objects passed where pytest types are expected; `object` used with `in`), while 2e reported
"mypy strict clean" — Claude had run `mypy src` only · AYI-TEC-330 says "the tool's code", the
gate command was not written down anywhere before the CI · Fixed with `typing.cast` / `Any`.
The exact gate commands should live in one place (Makefile target or CI) that the agent runs,
not be retyped from memory each increment.

### J49 — The tool's CI lives outside the tool
2f · METHOD · GitHub reads workflows only at the repository root, so the tool's workflow is
`.github/workflows/ay-integrity.yml` of the host repository (path filters, working directory
`tools/ay-integrity`); its tests find it by walking up from the tool · on extraction to its own
repository, the workflow and the `working-directory` move · Keep in mind for the extraction.

### J50 — CI criteria are verified by reading the workflow, not by a run
2f · METHOD · AYI-TEC-300.1 / 330.1 / 420.1 ("runs in CI") are ✅ through static tests of the
workflow file plus `actionlint`; the real evidence (a green run on GitHub) is outside what the
tool can observe, and none has happened yet (nothing pushed) · a ✅ that means "configured",
not "passing" · The matrix could show static evidence differently, or such criteria could use
`Verification: analysis` + a link to the CI run.

### J51 — Installing packages refused; dependencies declared twice
2f · ENV · `pip install types-PyYAML` was refused by the agent's permission classifier, so local
`mypy src tests` fails on the missing stubs until the dev container is rebuilt · the container
installs ay-integrity with `--no-deps`; its test / dev needs are duplicated in Transcripteur's
`pyproject.toml` (pyyaml, types-PyYAML added to both) · risk of drift between the two lists ·
Install the tool with its `[dev]` extra in the container instead of duplicating.

### Owner decisions 2026-12-08 (quinquies)
- J51 recommendation accepted: the dev container installs ay-integrity's own dependencies from its
  `pyproject.toml`; Transcripteur's `pyproject.toml` keeps only what its own gates need.
- SESSION-STATE v15 applied; go phase 3.

### J52 — The phase 3 to-do list was written from the requirements, not from the code
3 · AGENT · SESSION-STATE listed "API client (route form)" and "explicit operation ids" for
phase 3; reading the code shows the prototype makes no HTTP request at all (mock data inline) and
the server has a single route (`/api/health`) · the client and its checks (R001–R004, R010,
R030) have nothing to check until a screen calls a real route · the to-do list overstated the
ready work · Plan phases from `ayintegrity graph` / `trace --req` output, not from memory.

### Owner decisions 2026-12-08 (sexies)
- Phase 3 recommendations 1–4 accepted (local Nunito font, model revisions from the public Hugging
  Face API, TR-FUN-270 open points, characterization scope); go 3a.
- Owner asks for a GPLv2 licence (scope and "only / or later" to settle, see J58).

### J53 — Characterization tests found three bugs in the "validated" prototype
3a · METHOD · Tests written from the acceptance criteria before the ES-module split failed on the
prototype: (1) selecting words never opened the picker (`compareBoundaryPoints` constants
swapped — TR-FUN-480 never worked), (2) «Valider» of the correction emptied the dialog before
reading the field (only Enter worked, TR-FUN-510.3), (3) SRT times drifted by 1 ms (float
`t % 1`, TR-FUN-750.1). A page-error guard now fails any test with an uncaught JS error (bug 2
was silent) · the prototype was "validated" by eye; criteria-driven tests are stricter · Fixed
in the prototype before the split, so the refactoring itself changed no behaviour.

### J54 — Network download and file deletion refused by the agent's classifier
3a · ENV · Fetching the Nunito font (Google Fonts / GitHub) and deleting the superseded
`tests/ui/test_home.py` were refused · `TR-TEC-430.2` stays failing (T012) and `test_home`
gives a T030 until the owner acts · Owner-side actions listed in the report; agent work that
needs the network should be planned as owner steps.

### J55 — Mutation testing needs the whole project and a green suite
3a · TOOL · `make mutation` failed on Transcripteur: mutmut copies only the mutated paths, so the
server could not find `app/ui`, static tests could not read `.env.example`, and mutmut copies a
nested `also_copy` file without creating its folder · `ayintegrity mutation` now passes every
top-level entry of the project copy as `also_copy` (test added, AYI-FUN-900.1) · mutmut also
runs the whole suite first: one unrelated failing test (the missing font) blocks mutation
testing entirely — a coupling worth a `mutation.test_paths` option later.

### J56 — Ruff's confusable-character rules against French UI texts
3a · TOOL · RUF001–003 flag the typographic apostrophe (’) and the multiplication sign (×) of
the French UI texts that the tests must quote exactly · written as `\u2019` / `\u00d7` escapes
in test strings (less readable) rather than relaxing the rule without approval · Owner choice:
keep escapes, or allow these characters (`allowed-confusables`).

### J57 — Shared helpers and incidental coverage (T031)
3a · METHOD · DOM helpers (`modal`, `closeModal`, `input`) referenced the general requirements
they serve (TR-FUN-920 / 930), whose own tests never ran them → T031. Referencing the
requirements whose tests exercise them (430, 510, 710) and closing the export dialog in the 710
tests fixed it · for shared helpers, "which requirement" is a judgement call that the rule
forces to be made explicitly.

### J58 — Licence request versus dependency licences
3a · METHOD · The owner wants GPLv2. Several dependencies are Apache-2.0 (transformers,
huggingface-hub, lightning, tokenizers, safetensors, nltk, torchmetrics for Transcripteur;
coverage for ay-integrity), which the FSF considers incompatible with GPL-2.0-only (compatible
with GPLv3) · decision pending: GPL-2.0-only or GPL-2.0-or-later, which project(s) · no
requirement covers licensing yet.

### Owner decisions 2026-12-08 (septies)
- Licence: GPLv3 (J58 settled) → TR-TEC-800 (new area TEC-800, TEC-600 being full) and
  AYI-TEC-440 written `draft`; "only / or later" left as an open point.
- Font: the owner asks whether a standard font would do → proposal to change TR-TEC-430.2
  (system fonts, no font file), not applied before approval.

### J59 — A full area forces a new area for a small topic
3a · METHOD · TEC-600 (deployment) holds 600–690: no id left for the licence, which then opens
area TEC-800 with a single requirement · ids in steps of 10 inside fixed hundreds cap an area at
ten requirements · Consider steps of 5 or sub-areas when an area fills up.

### Owner decisions 2026-12-08 (octies)
- TR-TEC-430.2 changed (system fonts, no font file) and approved; TR-TEC-800 and AYI-TEC-440
  approved, `GPL-3.0-or-later`; SESSION-STATE v16 applied.
- README requested; project renamed «AyTranscripteur» → «AyTranscriptor» everywhere.

### J60 — A rename touches every file header
3a · METHOD · The project name sits in the `project:` header of 80 files: the rename bumped 80
versions for a change of no substance · the per-file version and project header make
repository-wide renames noisy · A single project name (e.g. read from `pyproject.toml`) instead
of a copy per header would avoid it; the product name «Transcripteur» (UI, `TRANSCRIPTEUR_`
settings, Kubernetes namespace) was left unchanged pending the owner's answer.

### J61 — Licence file named with the British spelling
3b · TOOLING · The owner saved the GPL text as `LICENCE`; criterion 800.1, both pyproject
`license-files` and the README name `LICENSE`, so the test kept failing although the owner
believed the file was added · the test message gave the fetch command but not the expected
name and the place it looked · Name the expected path in failure messages; renamed to
`LICENSE` and copied to `tools/ay-integrity/LICENSE`.

### J62 — Pinned model revisions need the network, refused to the agent
3b · METHOD · Fetching commit hashes from the public Hugging Face API was refused (curl, and
3 of 5 WebFetch calls); `mobiuslabsgmbh/faster-whisper-large-v3-turbo` now answers as
`dropbox-dash/faster-whisper-large-v3-turbo` · data that only exists outside the repository
(revisions, licences) cannot be produced by the agent under the sandbox · Make such data an
explicit owner step in the plan, with the exact command, before the increment starts.

### Owner decisions 2026-12-08 (nonies)
- `dropbox-dash/faster-whisper-large-v3-turbo` in the catalogue; WebFetch allowed on
  huggingface.co; settings prefix `TRANSCRIPTOR_`; revisions of the other models supplied by
  the owner.

### J63 — The contract check refused a fabricated server error in a browser test
3b · TOOLING (positive) · Two UI tests simulated a 500 with `route.fulfill`; the plugin failed
them with R030 (status not documented) · a test that invents a response the API cannot give
proves nothing about the real app · Simulated a dropped connection (`route.abort`) instead;
keep R030 on routed responses.

### J64 — mypy had never run on the app's tests
3b · TOOLING · `mypy app tests` found a pre-existing error in `test_direct_run.py` and the
missing `py.typed` of ay-integrity (its types were ignored by every importer) · the app's
quality gate runs mypy but nothing checked that it covered the tests, and the tool's own
tests never import it as an installed package · Added `py.typed`; worth a tool test that the
wheel ships it, and an app CI job (TR-TEC-740) running the same gates as the tool's.

### J65 — T031 judges shared client plumbing by one requirement
3b · METHOD · `ApiError` (TR-TEC-750, TR-FUN-270) stays a T031 warning for TR-TEC-750: only a
TR-FUN-270 browser test reaches its constructor · generic plumbing referenced by a technical
requirement is mostly exercised by functional tests · Accepted as a warning; a rule option
"technical requirement satisfied by any test executing it" could be considered.

### J66 — First mutation report on the app: one real gap among cosmetic survivors
3b · TOOLING · `make mutation` ran for the first time (48 T060 warnings). Most survivors are
cosmetic (FastAPI title, mount name, message texts, `indent=2`); one was real: every test
built the "present" model with `snapshot_dir()` itself, so a wrong cache layout would have
passed everywhere · tests that build their fixtures with the code under test are blind to
that code · Added a test writing the Hugging Face layout literally. The report would be easier
to act on if it ranked survivors (behavioural vs literal-only mutations).

### Owner decisions 2026-12-08 (decies)
- `GET /api/health` allow-listed for R004; SESSION-STATE v18 applied; go 3c.

### J67 — Silencing reflex: three times in two increments
3c · METHOD · I wrote `# type: ignore` (3b, 3c) and `# noqa: S603/S404/S607` (3c) before
remembering the rule "never silence without owner approval"; each was caught before the gates,
by me, not by a tool · `ayintegrity check` does not report new suppressions · A rule (e.g.
R0xx) listing `noqa` / `type: ignore` added since the last approved state would make the
owner's approval visible instead of relying on the agent's memory.

### J68 — Running an external program always trips ruff S603
3c · TOOLING · `subprocess.run([absolute_path, "-version"])` is flagged whatever the input;
the adapters layer exists precisely to run ffmpeg (and later the pipeline) · a project rule
set chosen before the architecture existed · Proposed: per-file ignore of S603 for
`app/server/adapters/**` only (owner decision pending; ruff stays red meanwhile).

### J69 — T030 depends on where a fixture or a cache runs the code
3c · TOOLING · A module-scoped fixture and an `@cache` on the library closure ran the product
code once, in the first test: the other tests "executed no code" (T030), and the cached
function looked incidental (T031) · per-test coverage attribution makes sharing expensive
setup look like missing proof · Function-scoped fixture plus `cache_clear()` in the tests
that claim the requirement; the docs could warn about scope and caches.

### J70 — Licence metadata is messy; the first compatibility check fails on `regex`
3c · METHOD · Of 122 runtime packages, ~80 declare an SPDX expression, the rest only
classifiers or free text, 6 nothing (pyannote-core/-database/-metrics/-pipeline,
pyannoteai-sdk, torchcodec). `regex` declares `Apache-2.0 AND CNRI-Python`, a licence the
FSF lists as GPL-incompatible · Owner decision needed (accept with justification, or not).

### J71 — pyannote pulls telemetry libraries
3c · METHOD (positive: found by the inventory) · The closure holds `opentelemetry-*` exporters
and `pyannoteai-sdk`, required by pyannote.audio 4 · TR-TEC-400 forbids telemetry · The
pipeline increment must check what pyannote sends and how to turn it off, with a test.

### J72 — Same silencing reflex twice more in 3d, despite J67
3d · METHOD · Wrote `# type: ignore[arg-type]` (a test) and `# noqa: S104` (a test) again;
both removed before the gates (an isinstance check; `ipaddress…is_unspecified`) · a journal
entry does not change behaviour · Confirms the J67 proposal: an ay-integrity rule listing new
suppressions in the diff, so the owner sees each one.

### J73 — Deployment files were invisible to traceability
3d · TOOLING · TR-TEC-360/680 showed ❌ "not implemented" although the Dockerfile, Makefile and
manifests implement them: `trace.code_paths` held only Python and pyproject · Added
`docker/Dockerfile`, `Makefile`, `k8s` to code_paths (headers are read; 9 manifests got a
`requirements:` line) · The `init` template could propose the deployment paths.

### J74 — Approved requirement outdated by the libraries it depends on
3d · METHOD · TR-TEC-670.2 says `TORCH_VARIANT=cpu|cu124`, but the lock resolves torch 2.8.0
and the cu124 index stops at torch 2.6 · nothing linked the requirement text to the resolved
versions · GPU lock postponed, owner decision (cu126/cu128?) and a requirement change.

### J75 — Misread a requirement, removed a behaviour it demanded
3d · METHOD · Read TR-TEC-360.1 ("manifests set no other application variable") as "no
variable", removed the `TRANSCRIPTOR_OFFLINE` patch of the offline component, while
TR-TEC-480.1 requires it; found only when adding the requirement reference to the file ·
`trace --req` on every requirement of a touched file before changing it would have shown
480 · Restored, test now checks the rendered component holds the variable.

### J76 — Licence exception must follow the shipped version, not the dev environment
3d · METHOD · The owner's `regex` exception was first pinned to the installed version
(2026.12.6); the lock ships 2026.12.8. The check judges the dev environment, the image ships
the lock · Exception now pinned to the lock version and a test compares them; the dev
environment should be installed from the lock (`make install`) to remove the gap.

### J77 — Tests needing docker / kubectl are skipped in the dev container
3d · TOOLING · 670.1/.3 runtime checks, 690.1 in-image, 600.1 docker mode and 680.2 rendering
need the host tools: 8 skips; ay-integrity shows ⚠ (correct) · Proof of these criteria
needs a host or CI run with docker; a CI job building the image is the natural place.

### J78 — A proprietary licence was reported as "unknown"
3d · METHOD (positive: found by a realistic fake) · `licence_of` kept only classifiers with
two levels, dropping `License :: Other/Proprietary License` (NVIDIA wheels): the GPU runtime
looked "not declared" instead of "proprietary". Found when the test's fake wheel copied the
real metadata · Fixed (only the bare `License :: OSI Approved` is ignored), cases added ·
Fakes built from real metadata find bugs that invented fakes hide.

### J79 — SESSION-STATE over its 150-line limit after an approved diff
3d · METHOD · The approved v19 diff only added lines; the file reached 158. Condensing older
history is itself a meaningful update, so it waits for the owner · Proposals should come
with the lines they remove when they push the file over its limit.

### J80 — `.gitignore` hid a source package; nothing noticed for weeks
4 (pre-commit) · TOOLING · `models/` (meant for the model cache) also ignored
`app/server/models/` (catalogue, inventory types): the first commit would have left them out
while every gate was green, since the gates read the working tree, not git. The end-of-line
comment also broke the `.ayintegrity/` pattern · Fixed (patterns anchored at the root) ·
Proposed ay-integrity rule: a file of `code_paths` / `test_paths` that git ignores is an error.

### J81 — Commit refused by the session's permissions
4 (pre-commit) · ENVIRONMENT · "commite tout" asked by the owner; `git commit` denied on main and
on a new branch; 312 files left staged · The owner commits, or allows `git commit` for the
session.

### J82 — The 6 "undeclared" licences were declared, in files
4 · TOOLING · pyannote-core/-database/-metrics/-pipeline, pyannoteai-sdk (MIT) and torchcodec
(BSD-3-Clause) ship `dist-info/licenses/LICENSE` but no metadata field · `licence_of` could
recognise the licence file's first line before answering `unknown`.

### J83 — Pipeline step 2 reported after its own work
4a · CODE · `process` reported step 2 only once recognition was done, so a client saw step 1
until the longest stage ended · caught by the progress test; fixed by reporting the stage at
its start. Lesson: assert the first event of each stage, not only the order of all events.

### J84 — pyannote telemetry is on by default
4a · CONFIDENTIALITY · pyannote.audio 4 sends metrics to otel.pyannote.ai unless
`PYANNOTE_METRICS_ENABLED=false` / `set_telemetry_metrics(False)` (J71 resolved) · found by
reading the library, no gate would have caught it. Proposed: an acceptance test with no
network route (the offline NetworkPolicy) that runs a real job.

### J85 — Approved requirements changed after an owner decision
4a · PROCESS · the owner decided mid-increment that models are never downloaded at runtime;
TEC-100/300/400 and FUN-200 texts were edited in place and kept `approved`, citing the
decision · the method says "clarification keeps the id, a different behaviour deprecates";
this was a different behaviour. Question for the post-mortem: is an owner decision in the
conversation enough to edit an approved text, or must it go back to `draft`?

### J86 — `mask` broke on a template nested in a substitution
4a · TOOLING · `` `…${c ? `<span>${x}</span>` : y}…` `` ended the outer template at the inner
backtick, so every later line of `logic.js` was mis-masked: code seen as text, comments as
code. V8 coverage then landed on the wrong functions → false T030 on `exportName` (FUN-770)
and the palette (FUN-320) · fixed: substitutions are scanned as code (js_esm v5, regression
cases). Lesson: the masker deserves property tests on generated JS.

### J87 — T030 revealed missing references, not missing tests
4a · METHOD · `FasterWhisper` implements cancellation (TEC-180) and local-only loading
(TEC-410) but its docstring did not say so · T030 is useful in both directions: wrong claim in
the test or missing reference in the code; the fix must be chosen by reading the requirement.

### J88 — A flaky test: SSE coalesces fast stages
4a · TEST · 1 failure in ~6 runs: the event stream sends the latest state, so steps 3–5 of the
fake pipeline can arrive as one event; the test required each step · the test now asserts what
the design guarantees (order, step 2 seen, ends on 5/done). Lesson: no gate detects flakiness;
`ayintegrity` could rerun the suite N times in CI (`pytest-randomly`/repeat).

### J89 — TR-TEC-720.2 contradicts the adapter tests
4a · REQUIREMENT · 720.2 "the default test suite imports no ML library", but the adapter tests
import torch, faster-whisper, WhisperX and pyannote (doubles replace only the model loaders) ·
open question for the owner: move them to a non-default marker, or reword 720.2 as "loads no
model".

### J90 — Mutation run older than the code it judged
4a · TOOLING · the mutation run (632 survivors, 101 T060) started before 4a and overlapped edits;
jobs, pipeline, exports were not mutated · rerun after each increment; ay-integrity could record
the source hash in the run and refuse a stale report.

### J91 — R003 forbids XMLHttpRequest, the only way to show upload progress
4b · TOOLING vs REQUIREMENT · TR-FUN-150.3 asks for a visible upload progress; `fetch` cannot
report it (streamed request bodies need HTTP/2), and R003 refuses `XMLHttpRequest` as
uncheckable · the UI shows «J'envoie le fichier…» without a percentage; open question for the
owner. ay-integrity could check `xhr.open(METHOD, URL)` like a literal-form fetch.
Decision (owner 2026-12-09): deviation accepted, recorded in the Notes of TR-FUN-150.

### J92 — R030 caught an impossible failure in a test
4b · METHOD (positive) · a test simulated a failed save with HTTP 503, which the contract does not
document; the runtime contract check refused it, so the test now simulates what really
happens (no answer from the server).

### J93 — Green gates, never run with the real models
4b · METHOD · 333 tests pass with the deterministic fakes, but the adapters have never processed a
real recording with the real models (no models in the dev container, no docker socket) · the
fakes prove the contracts between layers, not that faster-whisper / WhisperX / pyannote behave as
assumed. The planned acceptance tests (4e) close this; until then "done" means "done with fakes".

### J94 — First run with the real models: three defects the fakes could not show
4b · METHOD · with 336 green tests, the first real run found: (1) faster-whisper 1.2.1 calls
`av.open(metadata_errors=…)`, removed from the locked PyAV 19 — recognition crashed on any file;
(2) the alignment pairing was all-or-nothing: WhisperX splits a few words differently, so 0/173
words were realigned (TR-TEC-130.2 says per word); (3) `make models` ignored `models_dir`, so a
direct run never found what it downloaded · fixed: engines get the decoded samples in memory
(no library decoder runs), sequence pairing per word (157/173 realigned), `make models`
targets `models_dir`. Lesson: a fake must be backed by at least one contract test against the
real library (version drift), and a smoke run with real models belongs in the gates of any
increment that touches an adapter.

### J95 — A refused download leaves a model that looks present
4b · CODE · Hugging Face refused pyannote (403, gated) after a few small files: the snapshot
directory exists, so availability (`is_dir`) says "present"; a job would fail at step 3 with
"internal" instead of "model not available" · to fix: mark a snapshot complete only when
`fetch_all` succeeded, and test availability against that mark.

### J96 — The permission system and the owner's waiver disagree
4b · ENVIRONMENT · the owner authorised fetching a free voice recording; `curl` stayed denied by
the session settings (which Claude may not change); the web-fetch agent worked (LibriVox,
public domain) · the waiver path should be explicit: which tool, which hosts.

### J97 — Product scope found by testing for real
4b · REQUIREMENT · the real test file (a French chapter opening with an English epigraph)
showed that "language forced to fr" was a hidden assumption; the owner then asked for French
and English, detected automatically → drafts TR-FUN-180, TR-TEC-390. Real data reveals
requirements, not only bugs.

### J98 — First full job with real models: works, two text defects
4b · CODE · 72 s of real speech, two readers: 4 min on CPU (large-v3), speakers switched at the
right times. Defects: faster-whisper cuts words in pieces (« qu » + « 'il »), stored as separate
words → « qu 'il » in exports (fixed: pieces glued, `joined`); large-v3 without context drops
punctuation and capitals (a punctuated `initial_prompt` restores them; fidelity impact →
owner decision). The fake segments were well-formed words, so neither could show.

### J99 — Restarting the server for an update killed the owner's job
4b · PROCESS · I restarted the real server to load new code while the owner's 16 min recording
was at step 2; it came back « Pas réussi » (`interrupted`, as `TR-TEC-180.4` says). Nothing in
the method asks to check for running work before a restart, and the requirement accepted the
loss. → check `GET /api/jobs` before any restart; draft TR-FUN-280 (relaunch by itself once).

### J100 — Interface dead after an update: browser mixing old and new scripts
4b · CODE · Owner: « Réglages » shows nothing. Works in a fresh browser; the server sent no
`Cache-Control`, so a browser may reuse an old ES module beside a new one and the app module
fails to load (static page shown, no button responds). Every test uses a fresh browser, so the
gates cannot see it. → draft TR-FUN-970 (`no-cache` on UI files).

### J101 — CPU duration not visible before a long recording
4b · REQUIREMENT · `large-v3` as default was chosen for fidelity (TEC-120) without the cost on
CPU: ≈ 3.5× real time, so 16 min of audio ≈ 50 min. The owner switched the default to
`large-v3-turbo`. `TR-TEC-640` (CPU speed) had no measured reference to warn earlier.

### J102 — An approved functional requirement needs changes to approved technical ones
4b · METHOD · `TR-FUN-960` (approved) implies new behaviour in `TR-TEC-150/220/260/370` and
contradicts `TR-FUN-910` («texts in French»). The method has no state for "approved, change
pending": a draft status would turn implemented requirements into drafts. Workaround: the
proposed text in `Notes` as a pending change; code of the server part waits for approval.

### J103 — Browser tests silently depend on the browser's language
4b · TEST · Playwright's Chromium starts in `en-US`; with `TR-FUN-960.1` every French-text
assertion would have failed for an unrelated reason. Fixed once in `conftest.py` (`fr-FR`),
English per test with the `browser_context_args` marker. Environment assumptions of tests
should be explicit fixtures.

### J104 — "No French left" test found what review missed
4b · TEST · Scanning the English page for any piece of the French table found two static
texts (`#wtitle`, `#saved`) overwritten only by code paths, and the switch itself (legitimate,
excluded). A property-style check over the whole table beats one assertion per text.

### J105 — A cache fix cannot reach copies cached before it
4b · ENV · After FUN-970 (no-cache) was deployed, the owner's browser still showed dead buttons
(language switch, Réglages): the JS modules were cached heuristically *before* the header
existed, so the new `index.html` ran with old modules. A fresh browser worked. Tests copy the UI
with old mtimes but always start from an empty cache, so they cannot see the transition; one
hard reload is needed once. Lesson: ship cache rules with the very first served version.

### J106 — A behaviour change shows up as "broken" tests of other requirements
4b · TEST · Navigation by address (`TR-FUN-990.5`, reload keeps the screen) failed three tests
of other requirements (tips, language switch, resume) that relied on "reload = home": the
assumption was implicit, never a criterion. Also `hashchange` is asynchronous: with a paused
fake clock the example started after the clock had run; routing is now done at once on click.
A new header button «Fermer» made `get_by_role(name="Fermer")` ambiguous with the export
dialog's: scope locators to their container.

### J107 — "Implemented" requirements hid untested criteria, and real defects behind them
4b' · TRACE · 28 criteria had no test while their requirement counted as implemented (code
referenced it). Writing those tests found real gaps: a cancelled job kept its decoded audio
(`TR-FUN-240.2`), the name fields removed the focus outline (`TR-FUN-930.1`), the settings
button was 43.7 px wide (`TR-FUN-940.1`). T011 is the useful signal, not T010: a file-level
`requirements:` header makes a requirement look done long before its criteria are.

### J108 — A browser test can hang with no timeout
4b' · TEST · A `page.evaluate` promise waiting for `audio.ended` never resolved and the run
stalled until the shell's 10-minute limit. Playwright's `expect` has timeouts, raw promises do
not, and the suite has no per-test timeout (no pytest-timeout). Every in-page wait now carries
its own deadline; a suite-wide timeout would turn such hangs into failures.

### J109 — The "no model loaded" guard and the on-demand real-model tests collide
4c · TEST · `TR-TEC-720.2` (the default suite opens no model file, watched in conftest) and
`TR-TEC-730` (real-model tests `models`, run on demand) had no mechanism joining them: a
`models` test would have failed the guard. Added `--models` (without it, `models` tests are
skipped; with it, the guard ignores them) and `make test-models`. Requirements that name a
marker should say how it is selected.

### J110 — A log test found content leaking through exception messages
4c · TEST · `TR-TEC-470.1` written as specified (marker word through a full job) passed; adding
a failure whose message quotes the words showed `log.exception` copying it into the log. The
criterion only covered the happy path; the failure path is where content leaks. Failures are
now logged with the exception type and the code location only.

### J111 — Third-party async code under a paused fake clock hangs (again)
4c · TEST · `axe.run` waits on timers; with Playwright's paused clock the promise never
resolved (second hang after J108). Driving the clock in small steps until a result flag is set,
with a bounded loop, is the pattern for any in-page asynchronous library.

### J112 — Some configuration files cannot carry references
4c · TOOL · `TR-TEC-450` is implemented by `.gitignore` and `.dockerignore`, but ay-integrity reads
headers only from known suffixes (AYI-FUN-210): files without a suffix (`.gitignore`,
`.dockerignore`, and also `Makefile`, listed in `code_paths` but silently ignored) can never
reference a requirement, so T010 stays. Silent: nothing warns that a configured code path is
unreadable. Needs an AYI requirement change (names list, or a warning for unread paths).

### J113 — Times written in tests break when the data becomes real
190 · TEST · The UI tests held the example's word times as literals (clock values, zone bounds).
When the sound was built and the times came from alignment, about twenty tests failed for no
behaviour change. Tests now read the times from `example.json`. Lesson: a test's expected values
should come from the same source as the product data, not from a copy of it.

### J114 — A criterion with no measure missed a defect: the synthetic voice was not understood
190 · REQ · The 190 criteria check times, voices and size, but none says the sound says its words.
A French voice was unintelligible on its own lines and every test passed. A recognition check on
the whole sound found it. On short isolated clips, the recognizer invents text (repeated phrases),
so a voice scan on short clips misled the choice for two runs; only the whole sound with the
large model is a fair judge. Candidate criterion: "the sound is recognised as its text" (draft,
to propose).

### J115 — The defect was the voice model, not the voice, and its config said so
190 · METHOD · Four speakers of `fr_FR-mls-medium` failed on the same sentences: the model, not
the speaker, was weak. Two other French models (`gilles`, `mls_1840`) could not even say nasal
vowels: their phoneme map lacks the combining tilde, which their `.onnx.json` shows at once. A
cheap inspection of each candidate's files (phoneme map, sample rate, licence) before any long
listening run would have saved two runs. Choosing by measure (190.3 re-alignment and 190.6
recognition on the whole sound) settled it: upmc Pierre / siwis / upmc Jessica, 0 late words.

