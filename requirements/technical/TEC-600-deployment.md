<!-- version: 6 | path: requirements/technical/TEC-600-deployment.md | project: AyFondation/AyTranscriptor -->
# TEC-600 — Deployment and platforms

### TR-TEC-600 — Run anywhere locally
- **Status**: approved
- **Priority**: must
- **Statement**: The application SHALL run directly with Python, as a Docker container, or on a
  local Kubernetes cluster, with and without an NVIDIA GPU.
- **Acceptance criteria**:
  1. `TR-TEC-600.1` Each of the three modes serves the UI and `/api/health` (smoke test per mode).
- **Verification**: test
- **Source**: owner requests 2026-12-03

### TR-TEC-610 — Direct run
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-600
- **Statement**: `python -m app.server` SHALL start the application on the configured host and port.
- **Acceptance criteria**:
  1. `TR-TEC-610.1` Started with defaults, the UI answers on `http://127.0.0.1:8000/`.
- **Verification**: test
- **Source**: implemented skeleton

### TR-TEC-620 — Container image
- **Status**: deprecated
- **Priority**: must
- **Parent**: TR-TEC-600
- **Statement**: `docker/Dockerfile` SHALL build a ready-to-run image, CPU (default) or GPU
  variant, from the dependencies of `pyproject.toml`.
- **Acceptance criteria**:
  1. `TR-TEC-620.1` Runs as non-root user, exposes 8000, has a HEALTHCHECK on `/api/health`,
     declares volumes `/data` and `/models`, reads secrets from `/srv/secrets`.
  2. `TR-TEC-620.2` `TORCH_VARIANT=cpu|cu124` selects the torch build; the GPU image uses the GPU
     when run with `--gpus all`.
  3. `TR-TEC-620.3` Models are not in the image; they are downloaded on first run into `/models`.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (implemented, untested)
- **Notes**: Replaced by `TR-TEC-670` (2026-12-03: models embedded in the image).


### TR-TEC-630 — Kubernetes
- **Status**: deprecated
- **Priority**: must
- **Parent**: TR-TEC-600
- **Statement**: `k8s/` SHALL provide a Kustomize base and overlays `local` (CPU, Docker Desktop,
  `http://localhost:8000`) and `gpu`, launched with `make k8s-up`.
- **Acceptance criteria**:
  1. `TR-TEC-630.1` One replica, `Recreate` strategy, persistent volumes for data and models,
     probes on `/api/health`, non-root, no privilege escalation.
  2. `TR-TEC-630.2` `kubectl kustomize` renders every overlay (with and without the `offline`
     component) without error (test).
  3. `TR-TEC-630.3` `make k8s-down` keeps data and models; `make k8s-purge` removes everything.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (implemented, untested)
- **Notes**: Replaced by `TR-TEC-680` (2026-12-03: models embedded in the image).


### TR-TEC-640 — Processing speed on CPU
- **Status**: approved
- **Priority**: should
- **Parent**: TR-TEC-600
- **Statement**: On a CPU-only reference machine, processing SHOULD take at most 3 times the
  recording duration.
- **Acceptance criteria**:
  1. `TR-TEC-640.1` Measured on a 10-minute reference recording, recorded per release.
- **Verification**: analysis
- **Source**: CLAUDE.md v4 ("~1–3× audio duration")
- **Notes**: reference machine to define.

### TR-TEC-650 — Python and OS targets
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-600
- **Statement**: The application SHALL support the Python versions and operating systems decided
  by the owner.
- **Acceptance criteria**:
  1. `TR-TEC-650.1` CI runs the test suite on each supported Python version and OS.
- **Verification**: test
- **Source**: CLAUDE.md v4 (open decision 4)
- **Notes**: open decision — current working assumption Python 3.13 on Linux (container) and
  macOS; Windows? pyannote 4.x Python constraints to check.

### TR-TEC-660 — Development environment
- **Status**: approved
- **Priority**: should
- **Parent**: TR-TEC-600
- **Statement**: The devcontainer SHALL provide everything needed to develop and test: Python,
  ffmpeg, CPU torch, Playwright Chromium, Node + TypeScript (UI type check), Graphviz.
- **Acceptance criteria**:
  1. `TR-TEC-660.1` In a fresh devcontainer, `make install && make check && make test` succeeds.
- **Verification**: test
- **Source**: owner decisions 2026-12-03

### TR-TEC-670 — Container image with embedded models
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-600
- **Statement**: `docker/Dockerfile` SHALL build a ready-to-run image, CPU (default) or GPU variant,
  holding the pinned libraries (`TR-TEC-380`) and every model of the catalogue (`TR-TEC-370`), so
  that it runs and switches models without network access.
- **Acceptance criteria**:
  1. `TR-TEC-670.1` Runs as non-root user, exposes 8000, has a HEALTHCHECK on `/api/health`,
     declares the volume `/data` only, reads secrets from `/srv/secrets`.
  2. `TR-TEC-670.2` `TORCH_VARIANT=cpu|cu128` selects the torch build; the GPU image uses the GPU
     when run with `--gpus all`.
  3. `TR-TEC-670.3` Every catalogue model is downloaded at build time, at its pinned revision, into
     a read-only directory of the image; the Hugging Face token is passed as a build secret and is
     absent from every layer and from `docker history`.
  4. `TR-TEC-670.4` Started with `--network none`, the container completes a job with each
     speech-recognition model of the catalogue (`models` test).
- **Verification**: test
- **Source**: owner decision 2026-12-03 (models and libraries embedded in the image, managed by configuration; versions shown in the UI)
- **Notes**: GPU variant `cu128` (owner decision 2026-12-09): the locked torch 2.8.0 has no
  `cu124` build (that index stops at torch 2.6); GPU image on x86_64 only. Size: about 3 GB
  for `large-v3`, 1.6 GB for `large-v3-turbo`, 1.5 GB for `medium`,
  plus alignment and diarization models and torch (CPU about 1 GB, GPU about 5 GB).

### TR-TEC-680 — Kubernetes
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-600
- **Statement**: `k8s/` SHALL provide a Kustomize base and overlays `local` (CPU, Docker Desktop,
  `http://localhost:8000`) and `gpu`, launched with `make k8s-up`, using the image with embedded
  models.
- **Acceptance criteria**:
  1. `TR-TEC-680.1` One replica, `Recreate` strategy, a persistent volume for data only, probes on
     `/api/health`, non-root, no privilege escalation.
  2. `TR-TEC-680.2` `kubectl kustomize` renders every overlay (with and without the `offline`
     component) without error (test).
  3. `TR-TEC-680.3` `make k8s-down` keeps data; `make k8s-purge` removes everything.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (models and libraries embedded in the image, managed by configuration; versions shown in the UI)

### TR-TEC-690 — Software bill of materials
- **Status**: approved
- **Priority**: must
- **Parent**: TR-TEC-600
- **Statement**: The application SHALL know the exact version and licence of everything it runs:
  its own version, every Python library (direct and transitive, technical ones included: torch,
  CTranslate2, onnxruntime…), the technical system components (ffmpeg; CUDA and cuDNN in the GPU
  image) and every catalogue model.
- **Acceptance criteria**:
  1. `TR-TEC-690.1` The image build writes a CycloneDX JSON inventory; every installed Python
     package appears with name, version and licence (`unknown` when not declared), and a test fails
     when a package is missing from it.
  2. `TR-TEC-690.2` ffmpeg (and CUDA / cuDNN in the GPU image) appear with their versions.
  3. `TR-TEC-690.3` Every catalogue model appears with id, revision and licence.
  4. `TR-TEC-690.4` `GET /api/about` returns the inventory; `GET /api/about/sbom.json` downloads
     the CycloneDX file; in a direct run, the inventory is computed at start-up from the installed
     packages, ffmpeg and the catalogue.
- **Verification**: test
- **Source**: owner decision 2026-12-03 (models and libraries embedded in the image, managed by configuration; versions shown in the UI)

