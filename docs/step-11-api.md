# Step 11 — HTTP API, interface, Docker stack (11a) · VPS + shared Caddy (11b) · v1 · 2026-11-27

## 11a. What was built
- **`teyit/api.py` v1:** `POST /sor`, `GET /kaynak/{id}`, `GET /saglik`, `GET /` (UI). The Step 8–10 pipeline is
  called unchanged; the API only adds protection around it:
  - per-IP rate limit (6/min, 100/day), one worker + 4 waiting (else 503), body ≤ 2000 characters (pydantic), the
    pipeline's own 500-character limit after normalisation;
  - **daily model budget** (`TEYIT_GUNLUK_USD`, default $0.50): over the cap the request runs WITHOUT the model —
    advice rules and source lists only — until midnight UTC. A bill cannot grow unbounded and the site never errors
    because of it;
  - **privacy:** the LLM cache shipped in the image is read, never written (`Config.onbellek_yaz=False`), so a user's
    question is stored nowhere; the audit log is text-free (Step 10 S6); uvicorn access log off;
  - headers as in Kalkan: CSP `'self'` only (no inline script), nosniff, no-referrer, DENY, no-store.
- **UI (`teyit/static`):** one Turkish page; citations are buttons that open the source disclosure in a side panel,
  with its status (ilk / güncelleme / düzeltme / geçersiz) and the injection patterns that were removed from it.
  Five example questions cover the main behaviours: list (SQL), correction, poisoned disclosure, out of scope, advice.
  Every server string is escaped before it reaches the DOM.
- **Docker (`deploy/app`):** `db` (Step 7 image) + `api` (python 3.11-slim, CPU torch, Qwen3-Embedding baked in at build
  time, hub offline at run time, non-root, read-only root, no capabilities) + one-shot `ingest`. The build context is
  an allow-list (`.dockerignore`): `data/real/` and `data/blind/` cannot enter the image.

## 11a. Predictions (written before the first build)
| # | Prediction |
|---|---|
| Y1 | `make test` + `make test-db` green (API tests included) |
| Y2 | `make serve`: the five example questions answer from the shipped cache, $0, p50 ≈ 1 s (live model time from the cache) |
| Y3 | `make app-up`: build ≤ 15 min, image ≤ 3 GB; api healthy ≤ 60 s after start; `make app-ingest` ≤ 5 min (CPU embedding of 179 chunks) |
| Y4 | the stack gives the same answers as `make serve` for the five examples (same cache, same events digest d7e446cccbca) |
| Y5 | with `TEYIT_GUNLUK_USD=0` every model question degrades to a source list, advice is still refused |

## 11a. Results (2026-11-27)
| # | Result |
|---|---|
| Y3 | **Missed on size and time.** First build 18 min (predicted ≤ 15), image **4.11 GB** (predicted ≤ 3 GB): CPU torch + the 1.2 GB model + transformers. Three bugs surfaced on the way, each fixed: an inline comment on a Dockerfile `ENV` line (syntax error); a health check that built the context (loaded the model) and so timed out — and, on an empty database, kept the container "unhealthy", which blocked the very ingest that would fill it; `teyit/ingest.py` importing `eval/` (absent from the image — product code must not depend on evaluation code). Dockerfile v1.2 installs deps and the model before the code, so code edits no longer re-download 1.2 GB. |
| — | Ingest inside Docker: **events digest `d7e446cccbca` — identical to the Mac**; **vector digest `2611f88ef8d9` ≠ Mac `72715b797dcd`**. Same model, same text, different platform (Linux aarch64 torch vs macOS) → embeddings differ beyond 5 decimals. Reproducibility holds *within* an environment (Step 9), not across: answers cached on the Mac may miss on the stack and be fetched live (cents, budget-capped). The golden numbers of record stay the Mac's; the stack is checked with `make smoke`. Offline ingest now refuses to load when an extraction call is missing from the cache (it used to fall back to [A] silently). |

| Smoke | `make smoke` on the local stack: S01, A01, A10 OK (the tool then crashed on C05: unanswerable questions carry a text, not rows — fixed in v1.1). |

## 11b. VPS
**Capacity (measured 2026-11-27):** 4 vCPU, 5.8 GiB RAM of which 4.2 GiB available with Kalkan running (llama + api +
caddy), 2 GiB swap, 34 GB free disk. TEYIT's limits: api 2 GiB + db 512 MiB → fits, ≈ 1.7 GiB headroom.

**Design.** One Caddy for both projects (planned in Step 1): Kalkan's Caddy stays the only thing on 80/443 and gets a
second site block (`deploy/app/teyit.caddy`); both stacks share an external docker network `edge`, on which TEYIT's
API is reachable as `teyit-api`. Nothing else of TEYIT is published (the API binds 127.0.0.1 on the host; Postgres is
internal only). Runtime files only are rsynced (`make vps-gonder`); the image is built on the VPS (different CPU
architecture from the Mac). The OpenAI key lives in `deploy/app/.env` on the server (mode 600), with the daily cap
(`TEYIT_GUNLUK_USD`) as the in-app limit.

| # | Prediction (before the VPS run) |
|---|---|
| Y6 | Build on the VPS ≤ 25 min; image ≈ 4 GB |
| Y7 | After start: host `available` ≥ 1.5 GiB; teyit-api ≤ 1.6 GiB; Kalkan health unchanged |
| Y8 | Certificate for the new name ≤ 60 s; `make smoke URL=https://…` 5/5 OK; p50 ≤ 4 s (model calls dominate) |
| Y9 | Vector digest on the VPS differs from both Mac and local Docker (amd64); events digest `d7e446cccbca` |

## 11b. Results (2026-11-28)
| # | Result |
|---|---|
| Y6 | Build on the VPS **4.5 min** (predicted ≤ 25; the Mac's 18 min was the home-line model download). Image ≈ 4 GB. |
| Y8 | Certificate for `kap-teyit.duckdns.org` in **≈ 6 s** after the Caddy restart. `make smoke URL=https://kap-teyit.duckdns.org`: **5/5 OK**; S01 2.3 s, A01 4.5 s, A10 3.3 s, C05 0.9 s, T01 0 ms (rule refusal, no model) → p50 2.3 s. |
| Y9 | Events digest `d7e446cccbca` (same as Mac); vector digest `10c4acf25b56` (third value: Mac, Docker-on-Mac, VPS all differ). |
| — | First start on the VPS: `PermissionError` — the `./logs` bind mount is created root-owned on Linux, the API runs as uid 10001 (Docker Desktop on the Mac hides ownership). Logs moved to a named volume; the model is now loaded once even when a later start-up step fails. |

**Incident — Kalkan's domain served TEYIT (found by the check that was planned for it).** After the shared Caddy came
up, `https://kalkan-serhat.duckdns.org/saglik` answered with TEYIT's health JSON. Cause: a compose *service name* is
a DNS name on **every** network the service joins. TEYIT's service was called `api` (alias `teyit-api` added on
`edge`); Kalkan's Caddyfile proxies to `api:8000`; Caddy sits on both networks, so `api` resolved to either project.
Mitigation within minutes: disconnect TEYIT from `edge`. Fix: the service is now `teyit-api` (unique name, no
alias), nothing on `edge` is called `api` any more. Lesson for shared networks: unique service names, and the
"other site still answers as itself" check runs after every change to the shared proxy — it is the check that
caught this.
