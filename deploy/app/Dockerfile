# TEYIT · deploy/app/Dockerfile — API image: CPU torch + Qwen3-Embedding-0.6B baked in, synthetic data only   v1.2 · 2026-11-27
# Build context = repo root (see .dockerignore: allow-list; data/real and data/blind can never enter the image).
FROM python:3.11-slim

# read-only root at run time: HOME and caches point to the /tmp tmpfs (Dockerfile ENV lines cannot carry comments)
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/opt/hf TOKENIZERS_PARALLELISM=false HOME=/tmp XDG_CACHE_HOME=/tmp
WORKDIR /app

# 1) CPU-only torch first (the default wheel pulls CUDA, ~3 GB more), then the project with its extras
RUN pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.6,<3"
# dependencies are installed against a STUB package so that the slow layers (deps, 1.2 GB model) are not rebuilt
# when only our code changes (v1.2: first build re-downloaded the model on every code edit)
COPY pyproject.toml README.md ./
RUN mkdir teyit && touch teyit/__init__.py && pip install -e ".[api,db,embed]"

# 2) the embedding model is downloaded at BUILD time; at run time the hub is offline (no egress needed for it)
RUN python -c "from sentence_transformers import SentenceTransformer as S; S('Qwen/Qwen3-Embedding-0.6B', device='cpu')"
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1

COPY teyit ./teyit

# 3) synthetic corpus + LLM caches (extraction cache → offline ingest; QA cache → read-only, never written)
COPY data/synthetic ./data/synthetic
COPY data/llm_cache ./data/llm_cache
COPY db ./db

RUN useradd --system --uid 10001 --no-create-home teyit && mkdir -p /app/logs && chown teyit /app/logs
USER teyit
EXPOSE 8000
# liveness only (HTTP 200): readiness is the "hazir" field — an empty database must not make the container
# unhealthy, or `up --wait` blocks the very `make app-ingest` that would fill it
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/saglik', timeout=4)"
# client IP: our own trusted-proxy rule (TEYIT_GUVENILIR_VEKIL), so uvicorn's --proxy-headers stays OFF
CMD ["uvicorn", "teyit.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", \
     "--no-server-header", "--no-access-log"]
