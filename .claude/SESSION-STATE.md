<!-- =============================================================================
File: SESSION-STATE.md
version: 23
path: .claude/SESSION-STATE.md
project: AyFondation/AyTranscriptor
Description: Current project state. Single source of truth for "where are we".
             Updated in place; read at session start. SHALL stay <= 150 lines.
             v23: 4b' and 4c done, TR-FUN-190 (example sound), CI + badges. v22: phase 4b done (UI wired, navigation, playback). v21: phase 4a done, 4b started. v20: phase 0 history condensed. v19: phases 3c (inventory, «À propos») and 3d (locks, image, k8s) done.
============================================================================= -->

# Project State — AyTranscriptor

**Last updated:** 2026-12-10 (4b', 4c, TR-FUN-190, CI + badges).

---

## 1. Current stage

**Phase 1 done — Transcripteur aligned (phase 0: ay-integrity 0a–0f).**
- `requirements/`: 123 TR requirements (FUN 100–900, TEC 100–700), 283 criteria,
  all `approved`; `ayintegrity trace` → 0 error. ay-integrity: 63 AYI
  requirements, approved.
- `tools/ay-integrity/`: README + 7 docs + Claude assets. Increments 0a–0f: config,
  rule catalogue, requirement parser (T001–T003), static extraction (T010/T011/T020,
  TRACEABILITY.md, T050), pytest plugin + `report` (T012/T013/T030/T031/T040/T041),
  extractors python / js-esm / pydantic / fastapi and `graph`, `contracts` + `check`
  (R011, R020 layers with `:` / `|` siblings), `init` (assets, manifest, --update-claude).
  285 tests, coverage 97 %. Owner decisions 2026-12-03: functional = end to end through
  the product interface; T031 private helpers serve a file requirement; multi-line
  `requirements:` header; views include direct callees; the tool's graph is committed.
- Transcripteur: init / --update-claude applied; skeleton referenced (0 T020,
  0 T041); contracts generated (contracts/openapi.json, app/ui/js/contracts.js);
  layers + server component configured; 22 tests, coverage 96 % (floor 85,
  branches); matrix 7/123 verified; 107 T010 / 256 T011 (features to build);
  3 T030 on static tests (decision: option b, static-test marker, phase 2).
  Gate meanwhile: `check`, `contracts --check`, `trace --format-only`, pytest.
- Phase 2a: `static` test marker (AYI-FUN-620.2), coverage measured before
  conftests (J27). Owner change: models + libraries baked into the image, SBOM
  screen → TR-TEC-360/370/380/670/680/690, TR-FUN-270/950 approved (lock: uv).
- Phase 2b: js-esm with tree-sitter (handlers, calls, requests; AYI-FUN-530),
  API client checks R001–R004 (AYI-FUN-440); views from UI handler to server.
  304 tests, coverage 97 %. Dev container v9 (Python 3.12, uv, actionlint) +
  `make check-env`; rebuild pending.
- Phase 2c: R010 (`tsc` strict, generated config; AYI-FUN-450). R003 extended:
  URL builders, every API access in the client checked (AYI-FUN-440.5–.7).
- Phase 2d: browser fixture — V8 JS coverage per test (AYI-FUN-330), runtime
  contract R030 (AYI-FUN-340); Chromium needs CHROMIUM_ARGS across navigations.
  358 tests, coverage 95 %.
- Phase 2e: `trace --diff` (AYI-FUN-260), `mutation` + T060 (AYI-FUN-900),
  tool coverage gate 90 % (93.9 %, AYI-TEC-320), perf 20k lines < 5 s
  (AYI-TEC-160). 376 tests. AYI-FUN-330/340 approved (J44).
- Phase 2f: `.github/workflows/ay-integrity.yml` (3.12 + 3.13; ruff, mypy src
  tests, check / pytest / trace --check / report; actionlint). 380 tests, 63/63
  AYI ✅. Not yet run on GitHub (nothing pushed). Dev container v10 installs
  ay-integrity's own deps from its pyproject (J51); rebuild pending.
- Phase 3a: prototype split (index.html + css/app.css + js/logic|demo|dom|app.js),
  characterization tests first (3 prototype bugs fixed, J53), UI component 98 %
  (floor 85, tsc strict), CHROMIUM_ARGS + page-error guard, getHealth
  (TR-TEC-750.4), `make mutation` (ay-integrity: whole project copied, J55),
  system fonts (TR-TEC-430.2). Licence GPL-3.0-or-later approved (TR-TEC-800,
  AYI-TEC-440). LICENSE in both projects.
- Phase 3b: models.toml (5 models, pinned revisions; turbo from dropbox-dash),
  layers models/services/api, GET /api/models + PUT /api/models/current, choice
  in <data_dir>/preferences.json (choice > whisper_model > default), «Réglages»
  screen, api.js (R001–R004 active, GET /api/health allow-listed), prefix
  TRANSCRIPTOR_. 164 tests, server 98.3 %, UI 98.7 %. 270.2/.5 and 370.2 wait
  for the pipeline. First `make mutation`: 48 T060, mostly literal-only; cache
  layout gap now tested (J66); _RejectSecrets survivors: review in 3d.
- Phase 3c: inventory (GET /api/about, CycloneDX /api/about/sbom.json), «À propos» screen,
  licences.toml + compatibility test (regex exception, owner 2026-12-09), adapters layer
  (ffmpeg probe; S603 allowed there). 6 libraries without declared licence to review.
- Phase 3d: locks/cpu.txt + locks/cu128.txt (uv, universal, hashes; `make locks`), image v6
  (locked install, 5 models embedded read-only via build secret, build-time SBOM, offline,
  /data only; GPU cu128 x86_64, CUDA/cuDNN in the inventory), k8s without models volume,
  `app/server/build.py`, tests/deploy (docker/kubectl tests skipped in devcontainer; S603
  allowed there). 228 tests, 96.1 %. Deployment files in trace code_paths.
- Phase 4a: pipeline (decode → faster-whisper → WhisperX alignment → pyannote 4 → merge),
  jobs service (one worker, SSE, cancel, restart recovery), jobs API + exports; models never
  downloaded at runtime (owner 2026-12-09). 316 tests, 95.8 %. TR-TEC-720.2 reworded ("loads
  no model", watched by tests/conftest.py); S603 allowed in tests/server/fakes.py.
- Phase 4b: UI wired to the jobs API (import, progress, editor, exports, list, delete),
  navigation by address (#/, #/settings, #/about, #/example, #/recording/<id>; Back/Forward/
  reload, «×» + Escape, focus + announce: TR-FUN-980/990/840; TR-FUN-820 «Nouveau» deprecated),
  playback: passage stops at its end, «Enchaîner les passages» off by default, kept (TR-FUN-670).
  UI served with Cache-Control: no-cache (TR-FUN-970). TEC-220.3 / TEC-370.2 tested.
  141 TR requirements (137 approved, 4 deprecated); 398 tests, 96 %; trace: 62 errors
  (44 requirements without code or tests, see §4).
- Phase 4b': 28 untested criteria of "implemented" requirements tested; real defects found
  and fixed (cancelled job kept its audio, focus outline, 43.7 px button; J107).
- Phase 4c: confidentiality — logs without content even on failures (J110), accessibility
  checks (axe), real-model tests on demand (`--models`, `make test-models`; J109) on reference
  recordings SUMM-RE (fr) and AMI (en) (`make test-recordings`, TR-TEC-570): 3 passed.
- TR-FUN-190: example sound by Piper (`make example-audio`): fr upmc Pierre / siwis / upmc
  Jessica, en vctk 10/74/84; word times aligned on the sound; one voice model per person;
  «À propos» lists engine + voices. 190.6 added (recognised as its text). Licences
  CC-BY-4.0, CC-BY-SA-4.0 approved. Real-model tests 190.3/190.6 fr+en pass.
- CI `.github/workflows/ci.yml` (TR-TEC-700.1, never run yet: nothing pushed); README badges
  (TR-TEC-900) from `ayintegrity report --badges` (AYI-FUN-660), published on branch `badges`.
- Now: 145 TR requirements (139 approved, 4 deprecated, 2 draft), 66 AYI; 441 tests,
  server 94.2 %, UI 99.0 %; trace: 28 errors (TEC 200.1, 510, 530, 640–670, 710–790);
  report: 0 error. ay-integrity: 399 tests, 94.1 %.
- Post-mortem journal: `.claude/postmortem/integrity-journal.md` (J01–J115),
  appended as problems occur.
- `.claude/`: skills and rules installed (copies of tools/ay-integrity/claude +
  project rules `python-server.md`, `ui.md`).
- App skeleton unchanged: config/secrets, create_app (`/api/health`, UI at `/`),
  tests (never run), Docker image and Kustomize (never built/rendered).

---

## 2. Active decisions (2026-12-03)

- Method: requirements (`TR-` ids) → code references → tests on acceptance
  criteria → ay-integrity gates (check / trace / report); coverage ≥ 85 %
  server and UI, relevance over percentage (`TR-TEC-700`).
- UI ↔ API coherence: OpenAPI pivot + generated `contracts.js` + `tsc --checkJs`
  + runtime contract validation in functional tests (`TR-TEC-750`).
- ay-integrity: generic tool in `tools/ay-integrity/` (extract later), applies
  its own method (own requirements, prefix `AYI`); rule codes `R0xx` / `T0xx`.
- Prototype split into ES modules, protected by characterization tests first.
- Mutation testing: non-blocking report. Everything in English (FR UI texts quoted).
- 2026-12-04/08: explicit camelCase `operation_id` per route (TR-TEC-750.4);
  views include UI handlers (AYI-FUN-550.2); client requests in route form,
  literal URL only for EventSource (AYI-FUN-440.5, TR-TEC-750.5, J35).
- Single config / secrets in `secrets/` / Docker + Kustomize: see `TR-TEC-300`,
  `TR-TEC-600`.

---

## 3. Open questions (owner)

- AYI-TEC-230: priority-based enforcement vs a Target field.
- Open decisions in requirement Notes: click-to-play (`TR-FUN-640`), voice profiles
  (`TR-FUN-495`), multi-channel (`TR-TEC-160`), N2 separation (`TR-TEC-190`),
  Python/OS targets (`TR-TEC-650`), reference machine (`TR-TEC-640`).
- Owner to set `approved` in the files: AYI-FUN-660, TR-TEC-900 (approved 2026-12-10).
- TR-TEC-910 (published image, draft): pyannote redistribution, size / CPU only, trigger.
- Badge «ay-integrity» reflects `report` only (green while `trace` fails): extend 660.3?
- Owner listening: app/ui/example/fr.ogg, en.ogg; test-recordings summre-fr, ami-en.
- J112: files without suffix (.gitignore, Makefile) cannot carry references (AYI change).
- Ruff confusables (’ ×) in French test strings: escapes or allowed-confusables (J56).
- J43 (partly fixed): plugin browser code 74 % measured, rest runs in nested runs.
- Requirements edited after the no-download decision, kept approved (J85): confirm.
- J95: completion mark for downloaded model snapshots.
- Op1 check: end and gap passages; low-confidence threshold (TR-TEC-510).
- Live audio (browser mic, system audio, network stream): next version, requirements later.

---

## 4. Next planned action

Claude: first push → check the CI and the badges on GitHub; close the 28 trace gaps (TEC 510,
530, 640–670, 710–790, 200.1); remove the unused `player.simulated` text and simulated clock;
then 4d rename Transcriptor + licence files + attribution, 4e k8s acceptance tests.

---

## 5. Maintenance rules

- This file SHALL stay <= 150 lines.
- Claude proposes a diff before any meaningful update (stage / decision / next
  action); trivial deltas (date, typo) may be applied directly.
