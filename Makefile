# TEYIT · Makefile                                                          v2.6 · 2026-11-26
# All targets call .venv/bin/ directly (no activation needed).
VENV := .venv/bin
UA   := TeyitArastirma/0.1 (kisisel portfolyo; istekler arasi >=2 sn; github.com/serhatcamadan/teyit)
METHOD ?= A
CORPUS ?= main
SUBSET ?= all

.PHONY: install test lint spike spike-clean kap-diag synthetic synthetic-hard golden show blind-seal blind-verify \
        eval-extraction measure-A measure-B measure-C-dry measure-C ablation diag-B diag-C \
        install-embed db-up db-down db-psql ingest eval-structured eval-retrieval test-db \
        ask dev-answers dev-answers-replay qa-eval decide blind-run blind-grade \
        security-eval scan-secrets audit-deps serve app-up app-ingest app-down app-logs smoke \
        vps-gonder yayinla vps-ingest

install:         ## venv + dev dependencies
	python3 -m venv .venv && $(VENV)/python -m pip install -q -U pip && $(VENV)/pip install -q -e ".[dev,api,db]"
install-embed:   ## heavy: sentence-transformers + torch for Qwen3-Embedding-0.6B (Step 7+)
	$(VENV)/pip install -q -e ".[embed]"
test:
	$(VENV)/python -m pytest -q
lint:
	$(VENV)/ruff check .

# ---- Step 1: KAP access (suspended, see ADR-0001) -------------------------------------------------------------------
spike:           ## KAP access spike (~25 requests, >=2 s apart) → docs/spike-01-measurement.json (textless)
	$(VENV)/python tools/spike_kap.py --days 14 --per-type 5 --budget 40
spike-clean:     ## delete local spike cache
	rm -rf data/real/cache data/real/_spike
kap-diag:        ## ONE request to robots.txt: status + redirect (no body stored)
	@test ! -e data/real/KAP_STOPPED || { echo "STOP: data/real/KAP_STOPPED exists (waiting for MKK reply)"; exit 1; }
	@curl -sS -o /dev/null --max-time 20 -A "$(UA)" -w "www  → %{http_code} %{redirect_url}\n" https://www.kap.org.tr/robots.txt; \
	sleep 2; \
	curl -sS -o /dev/null --max-time 20 -A "$(UA)" -w "apex → %{http_code} %{redirect_url}\n" https://kap.org.tr/robots.txt

# ---- Step 3–4: data -------------------------------------------------------------------------------------------------
synthetic:       ## "Kurgusal Borsa" corpus (deterministic, seed 2026) → data/synthetic/
	$(VENV)/python -m teyit.synthetic --seed 2026 --count 150
synthetic-hard:  ## 20 hard ÖDA disclosures → data/synthetic/hard/
	$(VENV)/python -m teyit.synthetic --seed 2026 --hard
golden:          ## compile golden answers from the oracle → data/questions/golden.jsonl
	$(VENV)/python -m eval.golden
show:            ## read the corpus: make show | make show S=ZEYRQ | make show S=9000079
	@$(VENV)/python tools/show_corpus.py $(S)
blind-seal:      ## seal the blind set once (only the hash enters the repo)
	$(VENV)/python tools/blind_seal.py seal
blind-verify:    ## Step 9: verify the seal before the single measurement
	$(VENV)/python tools/blind_seal.py verify

# ---- Step 5–6: extraction -------------------------------------------------------------------------------------------
eval-extraction: ## make eval-extraction METHOD=A+C CORPUS=hard SUBSET=all  (textless result in eval/results/)
	$(VENV)/python -m eval.extraction --method $(METHOD) --corpus $(CORPUS) --subset $(SUBSET)
measure-A:       ## [A] main (all + c-subset) + hard
	$(VENV)/python -m eval.extraction --method A --corpus main
	$(VENV)/python -m eval.extraction --method A --corpus main --subset c-subset
	$(VENV)/python -m eval.extraction --method A --corpus hard
diag-B:          ## ONE uncached call to the local model: time, finish_reason, reasoning? (run before measure-B)
	$(VENV)/python tools/diag_llm.py B
diag-C:          ## same for gpt (~$0.002)
	$(VENV)/python tools/diag_llm.py C
measure-B:       ## [B] + [A+B] local, SAME subset as C (101 calls). Needs: ollama serve; ollama pull qwen3.5:4b
	$(VENV)/python -m eval.extraction --method B --corpus main --subset c-subset
	$(VENV)/python -m eval.extraction --method B --corpus hard
	$(VENV)/python -m eval.extraction --method A+B --corpus main --subset c-subset
	$(VENV)/python -m eval.extraction --method A+B --corpus hard
measure-C-dry:   ## [C] cost estimate first (no API call)
	$(VENV)/python -m eval.extraction --method C --corpus main --subset c-subset --dry-run
	$(VENV)/python -m eval.extraction --method C --corpus hard --dry-run
measure-C:       ## [C] + [A+C] (needs OPENAI_API_KEY; ~$0.20; A+C hits the cache → no extra cost)
	$(VENV)/python -m eval.extraction --method C --corpus main --subset c-subset
	$(VENV)/python -m eval.extraction --method C --corpus hard
	$(VENV)/python -m eval.extraction --method A+C --corpus main --subset c-subset
	$(VENV)/python -m eval.extraction --method A+C --corpus hard
ablation:        ## ablation table from eval/results/*.json
	@$(VENV)/python -m eval.ablation

# ---- Step 7: events + search (Postgres 18 + pgvector + pg_textsearch, Docker) ----------------------------------------
DB_URL   ?= postgresql://teyit:teyit@localhost:5433/teyit
EMBEDDER ?= hash
RESET    ?=
db-up:           ## build + start the dev database (first build ~2–4 min: compiles pg_textsearch)
	docker compose -f deploy/db/compose.yaml up -d --build --wait
db-down:         ## stop the database (data kept in the docker volume; add -v to delete it)
	docker compose -f deploy/db/compose.yaml down
db-psql:
	docker compose -f deploy/db/compose.yaml exec db psql -U teyit -d teyit
ingest:          ## make ingest METHOD=A+C EMBEDDER=qwen RESET=1   (A+C reads the LLM cache; --offline = no network)
	TEYIT_DB_URL=$(DB_URL) $(VENV)/python -m teyit.ingest --corpus main --method $(METHOD) --embedder $(EMBEDDER) \
	  --offline $(if $(RESET),--reset,)
eval-structured: ## events view vs oracle on the 20 structured golden questions
	TEYIT_DB_URL=$(DB_URL) $(VENV)/python -m eval.structured $(METHOD)
eval-retrieval:  ## BM25 vs vector vs RRF on open/unanswerable golden questions (same EMBEDDER as ingest!)
	TEYIT_DB_URL=$(DB_URL) $(VENV)/python -m eval.retrieval --embedder $(EMBEDDER)
test-db:         ## DB integration tests on a SEPARATE database (they TRUNCATE tables)
	docker compose -f deploy/db/compose.yaml exec -T db psql -U teyit -d teyit -qc "CREATE DATABASE teyit_test" 2>/dev/null || true
	TEYIT_TEST_DB_URL=postgresql://teyit:teyit@localhost:5433/teyit_test $(VENV)/python -m pytest -q tests/test_db.py

# ---- Step 8: router + narrow tools + RAG + gates -------------------------------------------------------------------
CLIENT ?= C
ask:             ## make ask Q="Ormisa Lojistik'in geri alım azami tutarı nedir?"   (CLIENT=C|B|none)
	TEYIT_DB_URL=$(DB_URL) $(VENV)/python -m teyit.qa "$(Q)" --client $(CLIENT) --embedder $(EMBEDDER) \
	  $(if $(OFFLINE),--offline,) $(if $(EXPLAIN),--explain,)
dev-answers:     ## full pipeline on the 40 golden questions + advice probe; C costs ≈ $0.10 (cache: data/llm_cache/qa_C)
	TEYIT_DB_URL=$(DB_URL) $(VENV)/python -m eval.answers --client $(CLIENT) --embedder $(EMBEDDER) --show
dev-answers-replay: ## same run from the committed cache only (no network): must reproduce dev-answers exactly
	TEYIT_DB_URL=$(DB_URL) $(VENV)/python -m eval.answers --client $(CLIENT) --embedder $(EMBEDDER) --offline

# ---- Step 9: scored QA + decision rule + the single blind measurement ------------------------------------------------
EXT ?= A+C
qa-eval:         ## make qa-eval EXT=A+C CLIENT=C   (DB must hold EXT: make ingest METHOD=$(EXT) RESET=1) · OFFLINE=1 = replay
	TEYIT_DB_URL=$(DB_URL) $(VENV)/python -m eval.qa_eval --extraction $(EXT) --client $(CLIENT) --embedder $(EMBEDDER) \
	  $(if $(OFFLINE),--offline,)
decide:          ## decision rule over every measured configuration (golden + blind once graded)
	$(VENV)/python -m eval.decide
blind-run:       ## ONCE per configuration, after `git tag pre-blind`: make blind-run EXT=A+C CLIENT=C EMBEDDER=qwen
	TEYIT_DB_URL=$(DB_URL) $(VENV)/python -m eval.blind run --extraction $(EXT) --client $(CLIENT) --embedder $(EMBEDDER)
blind-grade:     ## after filling data/blind/grades__*.jsonl by hand
	$(VENV)/python -m eval.blind grade

# ---- Step 10: security ---------------------------------------------------------------------------------------------
security-eval:   ## make security-eval CLIENT=C   (scanner + worst case are offline; inject/advice/user call the model)
	TEYIT_DB_URL=$(DB_URL) $(VENV)/python -m eval.security --client $(CLIENT) --embedder $(EMBEDDER) \
	  $(if $(OFFLINE),--offline,)
scan-secrets:    ## no API keys / auth headers in tracked files or the LLM cache (prints pattern names, never values)
	$(VENV)/python tools/scan_secrets.py
audit-deps:      ## known vulnerabilities in installed dependencies (pip-audit, queries PyPI/OSV)
	$(VENV)/pip install -q pip-audit && $(VENV)/pip-audit --skip-editable

# ---- Step 11: API + full stack in Docker ---------------------------------------------------------------------------
APP = docker compose -f deploy/app/compose.yaml
serve:           ## dev server on the dev DB (make db-up first): http://127.0.0.1:8001
	TEYIT_DB_URL=$(DB_URL) TEYIT_EMBEDDER=$(EMBEDDER) $(VENV)/uvicorn teyit.api:create_app --factory --host 127.0.0.1 --port 8001
app-up:          ## build + start db and api (first build ~10 min) → http://127.0.0.1:8001
	$(APP) up -d --build --wait db teyit-api
app-ingest:      ## load the synthetic corpus into the stack's own database (offline, from the shipped cache)
	$(APP) --profile ingest run --rm ingest
app-down:
	$(APP) down
app-logs:
	$(APP) logs --tail 50 teyit-api
smoke:           ## the five UI example questions against a running API: make smoke URL=http://127.0.0.1:8001
	$(VENV)/python tools/smoke_api.py $(or $(URL),http://127.0.0.1:8001)

# ---- Step 11b: VPS (runtime files only, no git on the server — same rule as Kalkan) -------------------------------
VPS ?= vps
VPS_DIR ?= teyit
VPS_COMPOSE = cd $(VPS_DIR)/deploy/app && docker compose -f compose.yaml -f compose.vps.yaml
vps-gonder:      ## rsync ONLY what the image needs (no data/real, data/blind, eval, tests, git history)
	rsync -az --delete --relative --exclude '__pycache__' --exclude 'deploy/app/.env' --exclude 'deploy/app/logs' \
	  pyproject.toml README.md .dockerignore teyit db data/synthetic data/llm_cache deploy/app deploy/db $(VPS):$(VPS_DIR)/
yayinla: test vps-gonder  ## test → send → (re)build + start on the VPS → health
	ssh $(VPS) '$(VPS_COMPOSE) up -d --build --wait db teyit-api && curl -s 127.0.0.1:8001/saglik'
vps-ingest:      ## load the synthetic corpus on the VPS (offline, shipped cache)
	ssh $(VPS) '$(VPS_COMPOSE) --profile ingest run --rm ingest'
