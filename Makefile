# TEYIT · Makefile                                                          v2.1 · 2026-11-24
# All targets call .venv/bin/ directly (no activation needed).
VENV := .venv/bin
UA   := TeyitArastirma/0.1 (kisisel portfolyo; istekler arasi >=2 sn; github.com/serhatcamadan/teyit)
METHOD ?= A
CORPUS ?= main
SUBSET ?= all

.PHONY: install test lint spike spike-clean kap-diag synthetic synthetic-hard golden show blind-seal blind-verify \
        eval-extraction measure-A measure-B measure-C-dry measure-C ablation diag-B diag-C

install:         ## venv + dev dependencies
	python3 -m venv .venv && $(VENV)/pip install -q -e ".[dev,api]"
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
