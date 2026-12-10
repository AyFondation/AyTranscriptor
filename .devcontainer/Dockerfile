# =============================================================================
# Dockerfile for AyTranscriptor Dev Environment
# version: 11
# path: .devcontainer/Dockerfile
# project: AyFondation/AyTranscriptor
# Description: Development container — Python 3.13 (deadsnakes), ffmpeg,
#              Claude Code CLI, app + test + dev dependencies, Playwright deps.
#              v10: ay-integrity's own dependencies (runtime + test + dev extras) read
#              from tools/ay-integrity/pyproject.toml, no longer duplicated in the
#              project's pyproject.toml (post-mortem J51).
#              v9: Python 3.12 (ay-integrity tested on 3.12 and 3.13, AYI-TEC-420),
#              actionlint (GitHub Actions workflows, phase 2f); uv comes with the dev
#              extra of pyproject.toml (lock files, TR-TEC-380). `make check-env` lists
#              every tool the gates need.
#              v8: TypeScript compiler (`tsc`, contracts.js check, R010).
#              v7: graphviz (`dot`, SVG graphs of ay-integrity); ay-integrity is
#              installed editable by postCreateCommand (source bind-mounted).
#              v6: dependencies read from pyproject.toml (requirements files
#              removed); Playwright system libraries installed (browser itself
#              downloaded by postCreateCommand as the developer user).
#              v5: reset from AyBomVulnScan — dropped Trivy/Grype/OSV scanner
#              binaries, kubectl and the docker group; added ffmpeg; torch is
#              installed from the CPU-only index (no GPU in this container,
#              avoids multi-GB CUDA wheels).
# =============================================================================

ARG TARGETOS=linux
ARG TARGETARCH=amd64
ARG LOCAL_WORKSPACE_FOLDER=/workspace
FROM --platform=${TARGETOS}/${TARGETARCH} ubuntu:22.04
ARG LOCAL_WORKSPACE_FOLDER=/workspace

ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=Europe/Paris

USER root

# Base tooling + ffmpeg + Python 3.13 via deadsnakes (single apt layer; no recommends).
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl wget git nano unzip tar ca-certificates gnupg lsb-release \
    software-properties-common build-essential libffi-dev \
    sudo jq file \
    ffmpeg graphviz \
    python3-pip python3-venv \
 && add-apt-repository ppa:deadsnakes/ppa -y \
 && apt-get update && apt-get install -y --no-install-recommends \
    python3.13 python3.13-venv python3.13-dev \
    python3.12 python3.12-venv \
 && apt-get clean && rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

# Make Python 3.13 the default for python3 and python.
RUN update-alternatives --install /usr/bin/python3 python3 /usr/bin/python3.13 2 \
 && update-alternatives --install /usr/bin/python  python  /usr/bin/python3.13 2

# Ensure pip targets Python 3.13.
RUN curl -sS https://bootstrap.pypa.io/get-pip.py -o /tmp/get-pip.py \
 && python3.13 /tmp/get-pip.py \
 && rm -f /tmp/get-pip.py

# Node.js (LTS) is required by the Claude Code CLI only.
RUN curl -fsSL https://deb.nodesource.com/setup_lts.x | bash - \
 && apt-get install -y --no-install-recommends nodejs \
 && apt-get clean && rm -rf /var/lib/apt/lists/*

# actionlint: static check of .github/workflows (pinned release, single binary).
ARG ACTIONLINT_VERSION=1.7.7
RUN curl -fsSL "https://github.com/rhysd/actionlint/releases/download/v${ACTIONLINT_VERSION}/actionlint_${ACTIONLINT_VERSION}_linux_amd64.tar.gz" \
    | tar -xz -C /usr/local/bin actionlint

# Claude Code CLI + pip baseline.
RUN npm install -g @anthropic-ai/claude-code typescript \
 && python3.13 -m pip install --upgrade --no-cache-dir pip setuptools wheel

# Runtime + test + dev dependencies, read from pyproject.toml (single source of
# truth — build context is the repo root, see devcontainer.json `context: ".."`).
# Only the dependency lists are installed here (layer cached while pyproject.toml is
# unchanged); the source is bind-mounted and imported via pytest's pythonpath.
# CPU-only torch index so torch/torchaudio resolve to CPU wheels.
COPY pyproject.toml /tmp/pyproject.toml
RUN python3.13 -c "import tomllib; p=tomllib.load(open('/tmp/pyproject.toml','rb'))['project']; print('\n'.join(p['dependencies']+p['optional-dependencies']['test']+p['optional-dependencies']['dev']))" > /tmp/requirements.txt \
 && python3.13 -m pip install --no-cache-dir \
      --extra-index-url https://download.pytorch.org/whl/cpu \
      -r /tmp/requirements.txt \
 && python3.13 -m playwright install-deps chromium \
 && rm -f /tmp/pyproject.toml /tmp/requirements.txt

# ay-integrity's own development dependencies, read from its pyproject.toml (J51); the tool
# itself is installed editable, without dependencies, by postCreateCommand.
COPY tools/ay-integrity/pyproject.toml /tmp/ayintegrity.toml
RUN python3.13 -c "import tomllib; p=tomllib.load(open('/tmp/ayintegrity.toml','rb'))['project']; e=p['optional-dependencies']; print('\n'.join(d for d in p['dependencies']+e['test']+e['dev'] if not d.startswith('ay-integrity')))" > /tmp/ayintegrity.txt \
 && python3.13 -m pip install --no-cache-dir -r /tmp/ayintegrity.txt \
 && rm -f /tmp/ayintegrity.toml /tmp/ayintegrity.txt

# Non-root developer user.
RUN useradd -m -s /bin/bash developer \
 && usermod -aG sudo developer \
 && echo "developer ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers \
 && mkdir -p /home/developer/.cache/huggingface \
 && chown -R developer:developer /home/developer/.cache

USER developer
WORKDIR ${LOCAL_WORKSPACE_FOLDER}

CMD ["/bin/bash"]
