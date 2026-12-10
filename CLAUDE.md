<!-- version: 7 | path: CLAUDE.md | project: AyFondation/AyTranscriptor -->
# Transcripteur — project context for Claude Code

Local tool that transcribes conversation recordings, separates the speakers, and lets a
non-technical user (target: a 10-year-old) assign voices and passages to people in a simple web UI.
Goals, in order: **fidelity/rigour**, **ease of use**, **confidentiality** (everything runs locally).

## Where things are defined
- **Requirements index**: `requirements/README.md`. Architecture, pipeline, data model, API, UI
  behaviour, configuration, confidentiality, quality gates are all requirements — not repeated here.
- **Where we are**: `.claude/SESSION-STATE.md` — read at session start.
- **Conventions per file type**: `.claude/rules/` (load automatically when editing matching files).
- **Method and tooling** (generic, reusable): `tools/ay-integrity/` (docs + Claude assets sources).

## Working rules
- Responses to the owner in French; code, comments, identifiers, configs, requirements and docs in English.
- Outline the plan and get validation before generating new files. Don't add docs/READMEs unless asked.
- No code without an `approved` requirement; requirements are written `draft`, only the owner approves.
- Every delivered file carries a header with lowercase `version:` (integer, +1 per delivery), `path:`
  (from repo root), `project:` and, for code and tests, `requirements:`.
- List all modified/generated files at the end of each response.
- Propose a diff before any meaningful update to `.claude/SESSION-STATE.md`.
- Secrets live only as files in `secrets/`: never read, print, log or ask for their values.
- Lessons learned: `/capture-lesson` into `.claude/learned/` (advisory, read on demand).
- Edit Claude skills/rules coming from ay-integrity in `tools/ay-integrity/claude/`, then reinstall
  the copies in `.claude/` — never edit the copies only.

## Layout
- `app/server/` FastAPI backend (`python -m app.server`); `app/ui/` web UI served at `/`.
- `tests/` mirrors `app/`; shared fixtures `tests/conftest.py`, `tests/helpers.py`.
- `pyproject.toml` single dependency list (+ `[test]`, `[dev]`) and tool config; `Makefile` shortcuts.
- `docker/Dockerfile` image; `k8s/` Kustomize (`make image && make k8s-up` → http://localhost:8000).
- `.devcontainer/` dev environment; `.env` (non-secret settings, template `.env.example`); `secrets/`.

## Prerequisites
- ffmpeg on PATH; Python 3.13 (see `TR-TEC-650`).
- Hugging Face read token in `secrets/HF_TOKEN`, conditions accepted for
  `pyannote/speaker-diarization-community-1`.

<!-- ayintegrity:begin -->
<!-- version: 2 | path: tools/ay-integrity/claude/claude-md-section.md | project: AyFondation/ay-integrity
     Block inserted into the project's CLAUDE.md by `ayintegrity init`. -->

## Requirements and integrity (ay-integrity)
- What to build is defined only in `requirements/` (ids `TR-FUN-…`, `TR-TEC-…`); no code
  without an `approved` requirement. Writing/changing requirements: skill `requirements`.
- Implementing behaviour: skill `traceable-dev` (contracts → code with references → tests per
  acceptance criterion → `ayintegrity check`, `pytest`, `ayintegrity trace`, `ayintegrity report`).
- Reference conventions load automatically from `.claude/rules/` when editing code, tests or
  requirements. Rule codes: `ayintegrity docs rules`.
<!-- ayintegrity:end -->
