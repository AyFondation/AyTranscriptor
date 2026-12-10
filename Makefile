# version: 11
# path: Makefile
# project: AyFondation/AyTranscriptor
# requirements: TR-TEC-380, TR-TEC-670, TR-TEC-680, TR-TEC-780, TR-TEC-730, TR-TEC-570, TR-FUN-190
# Description: shortcuts for tests, lint, image build, Kubernetes launch and the ay-integrity
#   gates (block managed by `ayintegrity init`).
#   image / k8s-* targets run on the host (docker + kubectl), not in the devcontainer.
#   v8: lock files (locks/), image with embedded models (HF token as build secret);
#   GPU variant cu128 (x86_64).

IMAGE     ?= aytranscriptor
OVERLAY   ?= local
NAMESPACE := transcripteur
CPU_INDEX := https://download.pytorch.org/whl/cpu
GPU_INDEX := https://download.pytorch.org/whl/cu128
# TR-TEC-380: one lock per torch variant, every platform of the image (amd64, arm64).
LOCK_FLAGS := --universal --python-version 3.13 --generate-hashes --emit-index-url \
              --index-strategy unsafe-best-match --custom-compile-command "make locks"

.PHONY: help check-env install models test test-ui test-models test-recordings example-audio lint mutation locks image image-gpu k8s-up k8s-down k8s-purge k8s-logs

help:
	@echo "check-env  verify the tools of the dev environment (after a rebuild)"
	@echo "install    install app + test + dev deps (CPU torch) in the current env"
	@echo "models     download every catalogue model into models/ (direct run; needs secrets/HF_TOKEN)"
	@echo "test       all tests (unit, integration, functional) with coverage gate (85%)"
	@echo "test-ui    functional tests only (browser, live server)"
	@echo "lint       ruff + mypy"
	@echo "mutation   surviving mutants per requirement (report, non-blocking; slow)"
	@echo "locks      regenerate locks/*.txt from pyproject.toml (after any dependency change)"
	@echo "image      build $(IMAGE):cpu        image-gpu  build $(IMAGE):gpu   (need secrets/HF_TOKEN)"
	@echo "k8s-up     create the Secret from secrets/ and apply k8s/overlays/\$$OVERLAY ($(OVERLAY))"
	@echo "k8s-down   stop the app, keep data   k8s-purge  delete everything (data too!)"
	@echo "k8s-logs   follow the app logs"
	@echo "contracts check trace report graph   ay-integrity gates (block at the end)"

# Presence only: secrets are tested for existence, never read or printed.
check-env:
	@fail=0; \
	for c in python3.13 python3.12 ffmpeg dot node tsc uv actionlint ruff mypy mutmut lint-imports ayintegrity git; do \
	  if command -v $$c >/dev/null 2>&1; then echo "ok       $$c"; else echo "MISSING  $$c"; fail=1; fi; \
	done; \
	for m in tree_sitter_javascript importlinter jsonschema hypothesis playwright yaml; do \
	  if python3.13 -c "import $$m" 2>/dev/null; then echo "ok       python: $$m"; else echo "MISSING  python: $$m"; fail=1; fi; \
	done; \
	if ls $$HOME/.cache/ms-playwright 2>/dev/null | grep -q chromium; then echo "ok       chromium (playwright)"; else echo "MISSING  chromium (python3.13 -m playwright install chromium)"; fail=1; fi; \
	if test -s secrets/HF_TOKEN; then echo "ok       secrets/HF_TOKEN (present)"; else echo "MISSING  secrets/HF_TOKEN"; fail=1; fi; \
	exit $$fail

install:
	python -m pip install --extra-index-url $(CPU_INDEX) -e ".[test,dev]"
	python -m playwright install chromium

# TR-TEC-410: the application never downloads; a direct run gets its models here, once.
models:  ## download the models into models_dir (TRANSCRIPTOR_MODELS_DIR), for a direct run
	python -m app.server.build models

test:
	python -m pytest --cov --cov-report=term-missing

test-ui:
	python -m pytest -m functional

test-models:  ## real-model tests, on demand (models/ filled by `make models`)
	python -m pytest --models -m models

test-recordings:  ## reference recordings of the real-model tests (SUMM-RE, AMI), about 1 GB
	python -m tests.recordings

example-audio:  ## the sound of the example (Piper voices + alignment models), into app/ui/example/
	python -m app.server.build example-audio

lint:
	python -m ruff check .
	python -m ruff format --check .
	python -m mypy app

# TR-TEC-780: mutated paths in [tool.ayintegrity.mutation] of pyproject.toml.
mutation:
	ayintegrity mutation

locks:
	uv pip compile pyproject.toml $(LOCK_FLAGS) --extra-index-url $(CPU_INDEX) -o locks/cpu.txt
	uv pip compile pyproject.toml $(LOCK_FLAGS) --extra-index-url $(GPU_INDEX) -o locks/cu128.txt

# TR-TEC-670.3: the token file is handed to BuildKit as a secret, never read here.
image:
	@test -s secrets/HF_TOKEN || { echo "Missing secrets/HF_TOKEN (Hugging Face read token)"; exit 1; }
	docker build -f docker/Dockerfile --secret id=HF_TOKEN,src=secrets/HF_TOKEN -t $(IMAGE):cpu .

image-gpu:
	@test -s secrets/HF_TOKEN || { echo "Missing secrets/HF_TOKEN (Hugging Face read token)"; exit 1; }
	docker build -f docker/Dockerfile --secret id=HF_TOKEN,src=secrets/HF_TOKEN \
	  --build-arg TORCH_VARIANT=cu128 -t $(IMAGE):gpu .

# One Secret key per file of secrets/ (same names as locally); .env stays on this machine.
# None is needed to run (models are in the image); the Secret is created for later ones.
k8s-up:
	mkdir -p secrets
	kubectl create namespace $(NAMESPACE) --dry-run=client -o yaml | kubectl apply -f -
	kubectl -n $(NAMESPACE) create secret generic transcripteur-secrets \
	  --from-file=secrets/ --dry-run=client -o yaml | kubectl apply -f -
	kubectl apply -k k8s/overlays/$(OVERLAY)
	@echo "Open http://localhost:8000"

k8s-down:
	kubectl -n $(NAMESPACE) delete deployment,service transcripteur --ignore-not-found

k8s-purge:
	kubectl delete -k k8s/overlays/$(OVERLAY) --ignore-not-found

k8s-logs:
	kubectl -n $(NAMESPACE) logs -f deployment/transcripteur

# ayintegrity:begin
.PHONY: contracts check trace report graph

contracts:  ## regenerate the API contracts (openapi.json, contracts.js)
	ayintegrity contracts

check:  ## static gates: contracts up to date, layers
	ayintegrity check

trace:  ## requirements, code and test links; writes the traceability matrix
	ayintegrity trace

report:  ## relevance of the last test run (run pytest first)
	ayintegrity report

graph:  ## workflow graph (JSON, Mermaid views, system SVG)
	ayintegrity graph
# ayintegrity:end
