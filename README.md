<!-- version: 3 | path: README.md | project: AyFondation/AyTranscriptor -->
# AyTranscriptor

[![CI](https://github.com/AyFondation/AyTranscriptor/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/AyFondation/AyTranscriptor/actions/workflows/ci.yml)
[![ay-integrity](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FAyFondation%2FAyTranscriptor%2Fbadges%2Fgates.json)](https://github.com/AyFondation/AyTranscriptor/actions/workflows/ci.yml)
[![coverage server](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FAyFondation%2FAyTranscriptor%2Fbadges%2Fcoverage-server.json)](https://github.com/AyFondation/AyTranscriptor/actions/workflows/ci.yml)
[![coverage ui](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FAyFondation%2FAyTranscriptor%2Fbadges%2Fcoverage-ui.json)](https://github.com/AyFondation/AyTranscriptor/actions/workflows/ci.yml)
[![requirements](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FAyFondation%2FAyTranscriptor%2Fbadges%2Frequirements.json)](requirements/TRACEABILITY.md)
[![licence](https://img.shields.io/badge/licence-GPL--3.0--or--later-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.13-blue)](requirements/technical/TEC-600-deployment.md)

A local tool that turns a recorded conversation into a written transcript, tells the speakers
apart, and lets anyone, a 10-year-old included, put a name on each voice and fix the text in a
simple web page (in French).

Its goals, in this order:

1. **Fidelity**: what was said, by whom, without invented words.
2. **Ease of use**: big buttons, few words, nothing can break, every edit can be undone.
3. **Confidentiality**: everything runs on your machine. No recording, transcript or usage data
   leaves it, and the page loads nothing from the internet.

> **Status: under construction.** The editor works on a built-in example recording: naming
> voices, reassigning passages, correcting words, playback and export preview. The server
> serves the page and a health check. Transcription itself (speech recognition with
> faster-whisper / WhisperX, speaker separation with pyannote) is not built yet.
> The container image and the Kubernetes manifests have not been validated yet.

## What it will do

- Import an audio or video file, optionally saying how many people speak.
- Transcribe it with word timings, separate the voices and mark the passages where several
  people talk at once.
- Review in a chat-like view: one colour per voice, words the model is unsure about underlined,
  click a word to hear it.
- Name the voices, merge two voices that are the same person, reassign a passage or a few words,
  correct the text. Everything is saved automatically and can be undone.
- Export to Word, plain text, subtitles (SRT, WebVTT) or JSON.
- Choose among the speech-recognition models shipped with the application, and see the version
  and licence of everything it contains.

The full list is in [requirements/](requirements/README.md), where each behaviour has its
acceptance criteria.

## Quick start (development)

Prerequisites: Python 3.13, ffmpeg on the `PATH`, and a Hugging Face read token. Accept the
conditions of `pyannote/speaker-diarization-community-1` first, then put the token in the file
`secrets/HF_TOKEN`. Secrets live only as files in `secrets/`, never in `.env`.

The simplest route is the dev container (`.devcontainer/`), which installs everything,
browser for the UI tests included:

```sh
make check-env              # every tool the checks need, and the token file (presence only)
python -m app.server        # then open http://127.0.0.1:8000 and try «Essayer avec un exemple»
make test                   # all tests with the coverage gate
make lint                   # ruff + mypy
```

Settings are read from `.env` at the repository root (template: [.env.example](.env.example)),
with the `TRANSCRIPTOR_` prefix, e.g. `TRANSCRIPTOR_PORT=8080`.

Container and Kubernetes (not validated yet): `make image && make k8s-up`, then
http://localhost:8000.

## How it is built

Nothing is coded without a requirement, and every requirement is proved by tests. Requirements
(`TR-FUN-…` for behaviour, `TR-TEC-…` for construction) live in [requirements/](requirements/).
Code and tests reference them, and [ay-integrity](tools/ay-integrity/) checks the whole chain:

```sh
make check     # contracts up to date, architecture layers, UI type check
make trace     # every requirement implemented and tested → requirements/TRACEABILITY.md
make report    # tests relevant to their requirements, coverage per component
make mutation  # surviving mutants per requirement (report only, slow)
```

| Folder | Content |
|---|---|
| `app/server/` | FastAPI backend (`python -m app.server`) |
| `app/ui/` | web page: plain ES modules, no build step, type-checked with `tsc` |
| `contracts/` | OpenAPI document generated from the server (with `app/ui/js/contracts.js`) |
| `tests/` | unit, integration and browser tests, mirroring `app/` |
| `requirements/` | what to build, with acceptance criteria |
| `docker/`, `k8s/` | container image and Kustomize manifests |
| `tools/ay-integrity/` | the traceability tool, generic and reusable |

## Licence

AyTranscriptor is free software: you can redistribute it and/or modify it under the terms of the
GNU General Public License, version 3 or (at your option) any later version
(`GPL-3.0-or-later`). See [LICENSE](LICENSE).
