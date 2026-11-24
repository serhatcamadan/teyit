# TEYIT · deploy/db/Dockerfile — PostgreSQL 18 + pgvector 0.8.x + pg_textsearch v1.4.0          v1 · 2026-11-24
# pg_textsearch ships no Docker image → built from source (C, make). Works on amd64 and arm64 (Apple Silicon).
FROM pgvector/pgvector:pg18
ARG PG_TEXTSEARCH_VERSION=v1.4.0
RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential git ca-certificates postgresql-server-dev-18 \
 && git clone --depth 1 --branch "${PG_TEXTSEARCH_VERSION}" https://github.com/timescale/pg_textsearch.git /tmp/pgts \
 && make -C /tmp/pgts -j"$(nproc)" && make -C /tmp/pgts install \
 && apt-get purge -y --auto-remove build-essential git postgresql-server-dev-18 \
 && rm -rf /var/lib/apt/lists/* /tmp/pgts
# pg_textsearch must be preloaded; CREATE EXTENSION alone is not enough
CMD ["postgres", "-c", "shared_preload_libraries=pg_textsearch"]
