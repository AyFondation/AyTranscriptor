<!-- version: 6 | path: requirements/technical/TEC-400-confidentiality.md | project: AyFondation/AyTranscriptor -->
# TEC-400 — Confidentiality and security

### TR-TEC-400 — Everything stays local
- **Status**: approved
- **Priority**: must
- **Statement**: Recordings, transcripts and exports SHALL never leave the machine (or the
  cluster): no cloud service, no telemetry, no external resource at runtime.
- **Acceptance criteria**:
  1. `TR-TEC-400.1` In offline mode, a full job (real models, `models` test) completes with all
     outbound network access blocked.
- **Verification**: test
- **Source**: CLAUDE.md v4 (goal "confidentiality")

### TR-TEC-410 — Offline mode
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-400
- **Statement**: Models SHALL be provided in `models_dir` before the application runs (embedded
  in the image, `make models` for a direct run); the server SHALL load them from there only and
  never attempt a download.
- **Acceptance criteria**:
  1. `TR-TEC-410.1` Every model loader is called in local-files-only mode (`HF_HUB_OFFLINE` /
     `local_files_only`), whatever the `offline` setting.
  2. `TR-TEC-410.2` A model missing from `models_dir` gives the dedicated error of
     `TR-FUN-250.3`.
- **Verification**: test
- **Source**: CLAUDE.md v4; owner decision 2026-12-09: models are never downloaded while the application runs

### TR-TEC-420 — No telemetry
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-400
- **Statement**: Telemetry of all libraries SHALL be disabled before they are used.
- **Acceptance criteria**:
  1. `TR-TEC-420.1` pyannote metrics disabled (`set_telemetry_metrics(False)`) and
     `HF_HUB_DISABLE_TELEMETRY=1` set before any model loads.
- **Verification**: test
- **Source**: CLAUDE.md v4

### TR-TEC-430 — Local UI assets
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-400
- **Statement**: The UI SHALL load no resource from outside the server (no CDN, no web font
  service).
- **Acceptance criteria**:
  1. `TR-TEC-430.1` Functional tests record every browser request: all go to the application's origin.
  2. `TR-TEC-430.2` The UI uses the fonts of the user's system (rounded system font first when
     available); it declares no `@font-face` and loads no font file.
- **Verification**: test
- **Source**: confidentiality goal; finding 2026-12-03 (prototype loads Google Fonts); owner
  decision 2026-12-08 (system fonts instead of a bundled font)

### TR-TEC-440 — Local-only listening
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-400
- **Statement**: Run directly, the server SHALL listen on `127.0.0.1` only; `0.0.0.0` is used only
  inside containers.
- **Acceptance criteria**:
  1. `TR-TEC-440.1` Default `host` is `127.0.0.1`; only the Docker image overrides it.
- **Verification**: test
- **Source**: confidentiality goal

### TR-TEC-450 — Data never committed or packaged
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-400
- **Statement**: Recordings, transcripts, exports, models, `.env` and `secrets/` SHALL be
  excluded from git and from container images.
- **Acceptance criteria**:
  1. `TR-TEC-450.1` `.gitignore` covers them; `.dockerignore` is an allow-list of code and
     `pyproject.toml` only.
- **Verification**: inspection
- **Source**: CLAUDE.md v4

### TR-TEC-460 — Upload hardening
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-400
- **Statement**: The server SHALL treat uploaded files and their names as untrusted.
- **Acceptance criteria**:
  1. `TR-TEC-460.1` A file name with `../`, absolute paths or control characters cannot write
     outside the job directory (file stored under a fixed name).
  2. `TR-TEC-460.2` Size limit enforced while streaming (`TR-FUN-170.3`).
  3. `TR-TEC-460.3` External tools are called without a shell, with argument lists.
- **Verification**: test
- **Source**: proposal

### TR-TEC-470 — Logs without content
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-400
- **Statement**: Logs SHALL contain no transcript text, no secret, and no file content; they MAY
  contain job ids, file names, durations and error codes.
- **Acceptance criteria**:
  1. `TR-TEC-470.1` Running a full job with a fake transcript containing a marker word: the marker
     never appears in captured logs.
- **Verification**: test
- **Source**: proposal

### TR-TEC-480 — Egress lockdown in Kubernetes
- **Status**: approved
- **Priority**: should
- **Parent**: TR-TEC-400
- **Statement**: The Kubernetes deployment SHALL offer an optional component denying all
  outbound traffic of the pod and enabling offline mode.
- **Acceptance criteria**:
  1. `TR-TEC-480.1` The `offline` component renders a deny-all-egress NetworkPolicy and
     `TRANSCRIPTOR_OFFLINE=true` for the deployment.
- **Verification**: test
- **Source**: owner decision 2026-12-03
