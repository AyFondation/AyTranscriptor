<!-- version: 12 | path: requirements/technical/TEC-300-config.md | project: AyFondation/AyTranscriptor -->
# TEC-300 — Configuration

### TR-TEC-300 — Single configuration
- **Status**: approved
- **Priority**: must
- **Statement**: All runtime configuration SHALL be declared once, in the `Settings` class of
  `app/server/config.py`, and SHALL be resolved the same way by the application, the tests, the
  Docker image and Kubernetes.
- **Acceptance criteria**:
  1. `TR-TEC-300.1` No module other than `config.py` reads `os.environ` (checked by a static test).
- **Verification**: test
- **Source**: owner decision 2026-12-03

### TR-TEC-310 — Settings and precedence
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-300
- **Statement**: Each setting SHALL have a type, a default and a validation; values SHALL be
  resolved with the precedence defaults < `secrets/` files < `.env` < environment variables.
- **Acceptance criteria**:
  1. `TR-TEC-310.1` Environment variables override `.env`, which overrides defaults.
  2. `TR-TEC-310.2` Invalid values (unknown device, threshold outside [0, 1], port outside
     1–65535) stop the start-up with a validation error.
  3. `TR-TEC-310.3` Names: `TRANSCRIPTOR_<FIELD>`; an empty value means "default".
- **Verification**: test
- **Source**: owner decision 2026-12-03 (implemented skeleton)

### TR-TEC-320 — `.env` and its template
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-300
- **Statement**: Non-secret local overrides SHALL live in a single, git-ignored `.env` at the
  repository root; `.env.example` SHALL list exactly the non-secret settings, with commented
  defaults.
- **Acceptance criteria**:
  1. `TR-TEC-320.1` A test fails when `.env.example` and `Settings` disagree.
  2. `TR-TEC-320.2` `.env.example` contains no secret key and names the required secret files.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (implemented skeleton)

### TR-TEC-330 — Secrets
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-300
- **Statement**: Secrets SHALL be stored only as files in `secrets/` (one file per secret, file
  name = secret name), never in `.env`, code, logs or tests.
- **Acceptance criteria**:
  1. `TR-TEC-330.1` A secret found in `.env` stops the start-up with a message telling to move it
     to `secrets/`.
  2. `TR-TEC-330.2` Secret values never appear in `repr`, logs or API responses.
  3. `TR-TEC-330.3` `secrets/` is git-ignored, excluded from the Docker build context, and not
     readable by Claude Code (deny rule `Read(**/secrets/**)`).
  4. `TR-TEC-330.4` In containers, secrets are read from `/srv/secrets` (mounted Kubernetes Secret).
- **Verification**: test
- **Source**: owner decision 2026-12-03 (implemented skeleton)

### TR-TEC-340 — Test isolation
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-300
- **Statement**: Tests SHALL use the same `Settings` class, never the developer's `.env`,
  `secrets/` or `TRANSCRIPTOR_*` / `HF_TOKEN` environment variables, and always temporary storage.
- **Acceptance criteria**:
  1. `TR-TEC-340.1` With a `.env`, a `secrets/HF_TOKEN` and `TRANSCRIPTOR_*` variables present,
     the test settings still hold the code defaults and temporary paths.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (implemented skeleton)

### TR-TEC-350 — Deployment overrides
- **Status**: deprecated
- **Priority**: must
- **Parent**: TR-TEC-300
- **Statement**: Deployments SHALL only override deployment-specific values (host, data and model
  directories, offline mode) through environment variables, without duplicating defaults.
- **Acceptance criteria**:
  1. `TR-TEC-350.1` The Docker image sets only `TRANSCRIPTOR_HOST`, `_PORT`, `_DATA_DIR`,
     `_MODELS_DIR`; the Kubernetes `offline` component sets only `TRANSCRIPTOR_OFFLINE`.
- **Verification**: inspection
- **Source**: owner decision 2026-12-03
- **Notes**: Replaced by `TR-TEC-360` (2026-12-03: models embedded in the image).

### TR-TEC-360 — Deployment overrides
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-300
- **Statement**: Deployments SHALL only override deployment-specific values through environment
  variables, without duplicating defaults; the image points the models directory to the models it
  embeds and runs offline.
- **Acceptance criteria**:
  1. `TR-TEC-360.1` The Docker image sets only `TRANSCRIPTOR_HOST`, `_PORT`, `_DATA_DIR`,
     `_MODELS_DIR` (the read-only directory of embedded models, `TR-TEC-670`) and
     `TRANSCRIPTOR_OFFLINE=true`; the Kubernetes manifests set no other application variable.
- **Verification**: inspection
- **Source**: owner decision 2026-12-03 (models and libraries embedded in the image, managed by configuration; versions shown in the UI)

### TR-TEC-370 — Model catalogue
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-300
- **Statement**: The models the application can use SHALL be declared once, in the versioned
  catalogue `models.toml` at the repository root, for every role (speech recognition, alignment,
  diarization); the image embeds all of them (`TR-TEC-670`); for a direct run, `make models`
  downloads them into `models_dir` beforehand (`TR-TEC-410`).
- **Acceptance criteria**:
  1. `TR-TEC-370.1` Each entry has a role, a Hugging Face id, a pinned revision (commit hash), a
     licence, and a label and a one-line description in French and in English (`label`,
     `description`, `label_en`, `description_en`); a test fails when a field is missing or a role
     has no default entry.
  2. `TR-TEC-370.2` Every model is loaded at its pinned revision, never at a moving reference.
  3. `TR-TEC-370.3` The `whisper_model` setting, when set, names a catalogue entry of the speech
     recognition role (start-up validation error otherwise) and replaces the catalogue default.
  4. `TR-TEC-370.4` `GET /api/models` lists the catalogue entries with their availability (present
     in `models_dir`) and the current choice of each role.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (models and libraries embedded in the image, managed by configuration; versions shown in the UI)
- **Notes**: owner decision 2026-12-09: models are never downloaded while the application runs (`make models` for a direct run).
  Labels in both languages: owner approval 2026-12-09 (`TR-FUN-960`); `GET /api/models` returns
  both, the UI shows those of its language.
  Initial content (owner decision 2026-12-08): speech recognition `large-v3`
  (most accurate), `large-v3-turbo` (faster, `dropbox-dash/faster-whisper-large-v3-turbo`; the
  default since owner decision 2026-12-09),
  `medium` (lighter); alignment `jonatasgrosman/wav2vec2-large-xlsr-53-french` (WhisperX default
  for French); diarization `pyannote/speaker-diarization-community-1`. Revisions read from the
  public Hugging Face API on 2026-12-08. A model is available when its snapshot at the pinned
  revision is present in `models_dir` (Hugging Face cache layout).

### TR-TEC-380 — Pinned libraries
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-300
- **Statement**: The Python libraries of the image SHALL be installed from lock files generated from
  `pyproject.toml` (exact versions and hashes, one per torch variant), committed with it; changing a
  library means changing `pyproject.toml` and regenerating the locks.
- **Acceptance criteria**:
  1. `TR-TEC-380.1` The image installs its libraries only from the lock of its variant, with hash
     checking.
  2. `TR-TEC-380.2` A test fails when a lock does not match the dependencies of `pyproject.toml`.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (models and libraries embedded in the image, managed by configuration; versions shown in the UI)
- **Notes**: Lock tool: `uv pip compile` (fast, hashes, per-platform) — owner decision
  2026-12-03.

### TR-TEC-390 — Languages
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-300
- **Statement**: The server SHALL process French and English recordings, one language per
  recording: the language chosen in «Réglages» (`TR-FUN-180.4`) or, by default, the one it
  detects among `fr` and `en`; recognition uses it and alignment uses the wav2vec2 model of that
  language from the catalogue.
- **Acceptance criteria**:
  1. `TR-TEC-390.1` Detection uses faster-whisper's language probabilities on several passages of
     the recording (not only its first 30 s) and keeps the more probable of `fr` and `en`.
  2. `TR-TEC-390.2` When the recording holds no speech or detection fails, the job uses the
     `language` setting (`fr` by default).
  3. `TR-TEC-390.3` The catalogue holds one alignment model per supported language, each with its
     language; the image embeds them all (`TR-TEC-670`); alignment loads the one of the job's
     language.
  4. `TR-TEC-390.4` The transcript metadata records the language used, how it was obtained
     (`chosen`, `detected` or `setting`) and the alignment model (`TR-TEC-560`).
  5. `TR-TEC-390.5` The language choice (`auto`, `fr`, `en`) is read and changed through the API,
     kept in the preferences file next to the model choice; any other value is refused (422).
- **Verification**: test
- **Source**: owner requests and decisions 2026-12-09 (French and English, detected
  automatically, one language per recording, forced in «Réglages»)
- **Notes**: `TR-TEC-120` and `TR-TEC-130` refer to this requirement for the language
  (clarification approved with it). English alignment model: `facebook/wav2vec2-base-960h`
  (licence and revision read from the Hugging Face API when added to the catalogue).
