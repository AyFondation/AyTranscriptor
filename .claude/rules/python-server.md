---
paths:
  - "app/server/**/*.py"
  - "tests/**/*.py"
---
<!-- version: 2 | path: .claude/rules/python-server.md | project: AyFondation/AyTranscriptor -->

# Python server and tests — project conventions

- Header docstring at the top of every file: `version`, `path`, `project`, `requirements`, `Description`.
- Configuration only through `Settings` (`app/server/config.py`): `get_settings()` or
  `app.state.settings`; never `os.environ` elsewhere. New setting ⇒ `.env.example` in the same
  change (`TR-TEC-300`).
- Secrets only as files in `secrets/` (`SecretStr` fields); never in `.env`, code, logs, tests or
  fixtures; never read, print or ask for their values (`TR-TEC-330`).
- Layers: `api → services → pipeline → adapters → models`; no import to the left (`TR-TEC-760`).
- ML libraries (faster-whisper, WhisperX, pyannote) only in `adapters`, behind `Protocol`
  interfaces with deterministic fakes; fakes injected via `create_app(...)` in tests only
  (`TR-TEC-720`).
- No network call at runtime except model download when not offline; no telemetry
  (`TR-TEC-400`). Logs never contain transcript text or secrets.
- `mypy --strict` and `ruff` clean; no `# type: ignore` / `noqa` without a reason in the comment.
- Tests: `tests/helpers.make_settings()` for settings (no `.env`, empty tmp secrets dir); never
  download models; tiny audio generated in the test (ffmpeg) when real decoding is needed.
