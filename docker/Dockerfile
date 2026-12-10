# syntax=docker/dockerfile:1
# =============================================================================
# version: 7
# path: docker/Dockerfile
# project: AyFondation/AyTranscriptor
# requirements: TR-TEC-360, TR-TEC-380, TR-TEC-670, TR-TEC-690, TR-TEC-440
# Description: runtime image of the application, ready to run without network access.
#   Build from the repo root (see `make image` / `make image-gpu`); the Hugging Face token is
#   a build secret, mounted for the model download step only (absent from every layer):
#     docker build -f docker/Dockerfile --secret id=HF_TOKEN,src=secrets/HF_TOKEN \
#       -t aytranscriptor:cpu .
#   - libraries: installed only from locks/<TORCH_VARIANT>.txt, hashes checked (`make locks`);
#   - models: every entry of models.toml at its pinned revision, read-only in /opt/models;
#   - inventory: CycloneDX file /srv/sbom.cdx.json written at build time.
#   Job data lives in /data (mount a volume). Configuration: same TRANSCRIPTOR_* variables as
#   app/server/config.py; secrets as files in /srv/secrets (none needed to run).
#   v2: secrets read from /srv/secrets (files), not from environment variables.
#   v6: locks, embedded models, build-time SBOM; /models volume removed.
# =============================================================================

ARG PYTHON_VERSION=3.13
ARG UV_VERSION=0.13.13

FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

# --- Stage 1: locked libraries in a virtualenv ---------------------------------
FROM python:${PYTHON_VERSION}-slim AS deps
ARG TORCH_VARIANT=cpu

RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
 && rm -rf /var/lib/apt/lists/*

COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /build
COPY locks/ locks/
# Only the lock of the variant, every file checked against its hash, nothing resolved here.
RUN uv venv /opt/venv --python /usr/local/bin/python \
 && uv pip install --python /opt/venv/bin/python --no-cache --require-hashes --no-deps \
      -r "locks/${TORCH_VARIANT}.txt"

# --- Stage 2: catalogue models at their pinned revisions -----------------------
FROM deps AS models
WORKDIR /srv
COPY app/ /srv/app/
COPY models.toml pyproject.toml /srv/
RUN --mount=type=secret,id=HF_TOKEN,target=/srv/secrets/HF_TOKEN \
    /opt/venv/bin/python -m app.server.build models /opt/models

# --- Stage 3: runtime ---------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim
ARG PYTHON_VERSION=3.13

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --create-home --shell /usr/sbin/nologin app \
 && mkdir -p /data /srv/secrets && chown app:app /data

COPY --from=deps /opt/venv /opt/venv
COPY --from=models /opt/models /opt/models
WORKDIR /srv
COPY app/ /srv/app/
COPY models.toml pyproject.toml /srv/

# GPU variant: faster-whisper (CTranslate2) needs the cuBLAS/cuDNN libraries shipped
# as pip wheels with torch cu12x; harmless on the CPU variant (paths absent).
ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LD_LIBRARY_PATH="/opt/venv/lib/python${PYTHON_VERSION}/site-packages/nvidia/cublas/lib:/opt/venv/lib/python${PYTHON_VERSION}/site-packages/nvidia/cudnn/lib" \
    TRANSCRIPTOR_HOST=0.0.0.0 \
    TRANSCRIPTOR_PORT=8000 \
    TRANSCRIPTOR_DATA_DIR=/data \
    TRANSCRIPTOR_MODELS_DIR=/opt/models \
    TRANSCRIPTOR_OFFLINE=true

# Code, models and inventory belong to root and are read-only for the app user.
RUN python -m app.server.build sbom /srv/sbom.cdx.json \
 && chmod -R a-w /opt/models /srv/app /srv/sbom.cdx.json

USER app
EXPOSE 8000
VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${TRANSCRIPTOR_PORT}/api/health', timeout=4)"

CMD ["python", "-m", "app.server"]
