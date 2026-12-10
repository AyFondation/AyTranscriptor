<!-- version: 6 | path: requirements/technical/TEC-200-api.md | project: AyFondation/AyTranscriptor -->
# TEC-200 — API, data model and storage

### TR-TEC-200 — API, data model and storage
- **Status**: approved
- **Priority**: must
- **Statement**: The server SHALL expose a local HTTP API (FastAPI) under `/api`, serve the UI at
  `/`, and store each job on disk; the transcript JSON is the source of truth from which every
  export is derived.
- **Acceptance criteria**:
  1. `TR-TEC-200.1` Every route is described in the generated OpenAPI contract with its request,
     responses and error statuses (`TR-TEC-750`).
- **Verification**: test
- **Source**: CLAUDE.md v4 (architecture, proposed API)

### TR-TEC-210 — Transcript data model
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-200
- **Statement**: The transcript SHALL follow this model (compatible with the prototype):
  `{file, duration, device, revision, meta, speakers: [{id, name, color}], words: [{id, w, s, e, p, spk, ov, fx}]}`.
- **Acceptance criteria**:
  1. `TR-TEC-210.1` Field meanings: `s`/`e` seconds, `p` probability in [0, 1], `spk` id of an
     existing speaker, `ov` overlap id or `null`, `fx` 1 if corrected by the user else 0.
  2. `TR-TEC-210.2` Validation rejects: `s > e`, `e > duration + 0.5`, words not ordered by `s`,
     unknown `spk`, duplicate word or speaker ids, colour not `#rrggbb`.
  3. `TR-TEC-210.3` `revision` is an integer incremented by each save (`TR-FUN-550.4`); `meta` is
     described in `TR-TEC-560`.
  4. `TR-TEC-210.4` The model is defined once (pydantic) and published in the OpenAPI contract.
- **Verification**: test
- **Source**: CLAUDE.md v4 (data model); `revision`, `meta` added (proposal)

### TR-TEC-220 — Create a job
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-200
- **Statement**: `POST /api/jobs` SHALL accept a multipart upload with `num_speakers` and return
  the new job.
- **Acceptance criteria**:
  1. `TR-TEC-220.1` 201 with `{id, file, status: "queued", created}`; the id is a random UUID.
  2. `TR-TEC-220.2` 413 above the size limit (`TR-FUN-170`); 415 for a file that is not audio or
     video (`TR-FUN-120.3`); 422 for an invalid `num_speakers`.
  3. `TR-TEC-220.3` The upload is streamed to disk (memory use independent of file size).
  4. `TR-TEC-220.4` The upload MAY carry `ui_language` (`fr` | `en`, default `fr`), the language
     of the interface that sends it, kept with the job; 422 for another value.
- **Verification**: test
- **Source**: CLAUDE.md v4; `ui_language`: owner approval 2026-12-09 (`TR-FUN-960`)

### TR-TEC-230 — Progress events
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-200
- **Statement**: `GET /api/jobs/{id}/events` SHALL stream the job progress as Server-Sent Events.
- **Acceptance criteria**:
  1. `TR-TEC-230.1` The first event gives the current state; later events are sent on every
     state or progress change; the stream ends after `done`, `failed` or `cancelled`.
  2. `TR-TEC-230.2` Event payload: `{status, step, percent, device, error}` (`TR-TEC-180.2`).
  3. `TR-TEC-230.3` `POST /api/jobs/{id}/cancel` requests cancellation (202); 409 if the job is
     already finished; 404 for an unknown job.
- **Verification**: test
- **Source**: CLAUDE.md v4

### TR-TEC-240 — Read and save the transcript
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-200
- **Statement**: `GET /api/jobs/{id}/transcript` SHALL return the current transcript;
  `PUT /api/jobs/{id}/transcript` SHALL replace it after validation.
- **Acceptance criteria**:
  1. `TR-TEC-240.1` GET: 200 with the transcript; 404 unknown job; 409 when the job is not `done`.
  2. `TR-TEC-240.2` PUT: 200 with the new `revision`; 422 invalid transcript (`TR-TEC-210.2`);
     409 when the sent `revision` is not the current one.
  3. `TR-TEC-240.3` The write is atomic (temporary file + rename): a crash never leaves a
     truncated transcript.
- **Verification**: test
- **Source**: CLAUDE.md v4

### TR-TEC-250 — Serve the audio
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-200
- **Statement**: `GET /api/jobs/{id}/audio` SHALL serve a browser-playable version of the
  recording with HTTP Range support.
- **Acceptance criteria**:
  1. `TR-TEC-250.1` `Range: bytes=a-b` gives 206 with the exact bytes and `Content-Range`; no
     Range gives 200; an invalid range gives 416.
  2. `TR-TEC-250.2` The audio served is playable by Chromium and Firefox (original if supported,
     otherwise a converted copy made at decode time).
- **Verification**: test
- **Source**: CLAUDE.md v4

### TR-TEC-260 — Exports
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-200
- **Statement**: `GET /api/jobs/{id}/export?fmt=docx|txt|srt|vtt|json` SHALL produce the export
  from the saved transcript.
- **Acceptance criteria**:
  1. `TR-TEC-260.1` Correct `Content-Type` and `Content-Disposition` with the file name of
     `TR-FUN-770`.
  2. `TR-TEC-260.2` 422 unknown format; 404 unknown job; 409 job not `done`.
  3. `TR-TEC-260.3` Exports are built only from the transcript JSON (no other state).
  4. `TR-TEC-260.4` `lang=fr|en` (default `fr`) chooses the language of the fixed words of the
     export («(en même temps)» / "(at the same time)", «Transcription : » / "Transcript: "); the
     names and the text of the transcript are never translated; 422 for another value.
- **Verification**: test
- **Source**: CLAUDE.md v4; `lang`: owner approval 2026-12-09 (`TR-FUN-960`)

### TR-TEC-270 — List and delete jobs
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-200
- **Statement**: `GET /api/jobs` SHALL list jobs, most recent first; `DELETE /api/jobs/{id}`
  SHALL delete a job and all its files.
- **Acceptance criteria**:
  1. `TR-TEC-270.1` List items: `{id, file, status, created, duration}`.
  2. `TR-TEC-270.2` DELETE: 204, job directory removed; a running job is cancelled first; 404
     unknown job.
- **Verification**: test
- **Source**: CLAUDE.md v4; `TR-FUN-830`

### TR-TEC-280 — Health and client settings
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-200
- **Statement**: `GET /api/health` SHALL report liveness; `GET /api/settings` SHALL give the UI
  the settings it needs.
- **Acceptance criteria**:
  1. `TR-TEC-280.1` `/api/health` answers 200 `{"status": "ok"}` without touching ML models
     (used by Docker HEALTHCHECK and Kubernetes probes).
  2. `TR-TEC-280.2` `/api/settings` gives `low_confidence` (`TR-FUN-340.3`) and the maximum upload
     size (`TR-FUN-170.1`); never a secret.
  3. `TR-TEC-280.3` The UI is served at `/`; `/api/*` routes are never shadowed by static files.
- **Verification**: test
- **Source**: implemented skeleton; proposal (`/api/settings`)

### TR-TEC-290 — Job storage
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-200
- **Statement**: Each job SHALL live in its own directory `<data_dir>/jobs/<id>/` holding
  `job.json` (state), the source file, `audio.wav`, `transcript.original.json` (write-once) and
  `transcript.json` (current).
- **Acceptance criteria**:
  1. `TR-TEC-290.1` Paths are built from the job UUID only; user file names are never used as
     paths (`TR-TEC-460`).
  2. `TR-TEC-290.2` `transcript.original.json` is never rewritten once created (`TR-FUN-560`).
  3. `TR-TEC-290.3` Jobs survive a server restart (`TR-FUN-800.1`).
  4. `TR-TEC-290.4` At start-up, `data_dir` and `models_dir` are created if missing.
- **Verification**: test
- **Source**: proposal; criterion 290.4 (implemented skeleton): owner decision 2026-12-03
