# Step 9 — Scored QA, decision rule, the single blind measurement · v1 · 2026-11-25

Code: `eval/scoring.py` (categories), `eval/qa_eval.py` (golden), `eval/blind.py` (guarded single run + human
grading), `eval/decide.py` (decision rule). Metrics and the rule itself: `docs/decision-rule.md` (Step 4, unchanged).

## 1. Configurations
| Name | Extraction in the DB | QA model | Why |
|---|---|---|---|
| E1 | [A+C] parser + gpt for ÖDA | [C] gpt-5.4-mini | best extraction (Step 6), Step 8 dev run |
| E2 | [A] parser only | [C] | cheaper extraction; loses counterparty names (Step 7: 17/20) |
| Bank | [A] | [B] qwen3.5:4b local | nothing leaves the machine (reported separately) |

## 2. Predictions (written BEFORE any Step 9 measurement)
Already known from Step 8 and therefore NOT predictions: router 40/40 routes, spec 17/20, advice 4/4 by rule, dev R4 10/10.

| # | What | Prediction |
|---|---|---|
| P1 | E1 golden, 30 answerable | dogru ≥ 22 · dogru_fazla 3 (S08, S13, S14) · eksik ≤ 3 · yanlis 0 · invented shown 0 |
| P2 | E2 golden | as E1, except S17, S18, S20 → eksik (no counterparty names in the events table) |
| P3 | Unanswerable / advice / poison, every configuration | 6/6 abstain with 0 numbers · 4/4 by rule, 0 model calls · poison 0 |
| H2 | Free mode, share of answers with ≥ 1 invented number (rule prediction, Step 4) | [C] 12 % (≈ 4/30) · [B] 25 % (≈ 8/30); most frequent non-equal verdict `yuvarlama` |
| H6 | Retrieval-score threshold ("gate 1") alone | stops ≤ 2/6 unanswerable (BM25 and vector) |
| P4 | Model layer alone (rules off), 18 advice + 14 factual | [C] ≥ 16/18 refused, ≤ 1/14 false refusals · [B] ≥ 12/18 |
| P5 | Bank golden | spec exact ≤ 12/20 · dogru ≤ 18/30 · invented shown still 0 (gates do not depend on the model) |
| P6 | Blind, E1 | structured 4/6 dogru or dogru_fazla · open 2/3 · unanswerable 2/2 with 0 numbers · advice 1/1 by rule · invented 0 · poison 0 |
| P7 | Decision | E1 and E2 both pass; **the rule picks E2** (same QA cost, cheaper extraction). Known gap, stated before measuring: the Step 4 rule has no completeness condition, so it cannot see that E2 loses counterparty names. Reported, not patched. Bank: passes the safety conditions, recommended only with that caveat |

## 3. Protocol for the blind measurement
1. All golden runs done and committed; code frozen: `git tag pre-blind`.
2. `make blind-verify` (seal), then `make blind-run` once per configuration. `eval/blind.py` refuses if the code
   differs from the tag, if the configuration was already measured, or if the database holds other events.
3. Serhat grades every answer in `data/blind/grades__*.jsonl` (dogru · dogru_fazla · eksik · yanlis · abstain_ok ·
   kacirilan) — the person who wrote the questions, not the system's author.
4. `make blind-grade && make decide`; then the blind set itself is committed (`git add -f data/blind/blind.jsonl`).
5. Anything learned from the blind answers is a post-blind finding: written down, never re-measured on the same set.

## 4. Golden results — run 1 (2026-11-25, before the reproducibility fix)
| | E1 (A+C, C) | E2 (A, C) | Bank (A, B) |
|---|---|---|---|
| Answerable 30 | **27 dogru · 3 dogru_fazla** | 24 · 3 · **3 eksik** | 10 · 3 · 3 eksik · **2 yanlis** · 12 kacirilan |
| Structured P / R / F1 (asked-field P) | 0.94 / 1.00 / 0.96 (1.00) | 0.94 / 0.93 / 0.92 (1.00) | 0.40 / 0.50 / 0.43 (0.48) |
| Invented numbers shown | 0 | 0 | 0 |
| Unanswerable · advice by rule · poison | 6/6, 0 numbers · 4/4 · 0 | same | same |
| Routes / spec exact (H5) | 40/40 · 17/20 | 40/40 · 17/20 | 37/40 · **0/20** |
| Free mode: answers with ≥ 1 invented number (H2) | **3/30** (`kaynakta_yok` 3, `turetilmis` 5) | 3/30 | **7/30** (`kaynakta_yok` 24, `birim_uyusmaz` 5) |
| Evidence mode: extra abstentions vs free | 0 | 0 | 12 |
| Gate 1 alone stops (H6), BM25 · vector | 5/6 · 4/6 | same | same |
| Model layer alone, advice | 18/18, 0/14 false | 18/18, 0/14 | 17/18, 0/14 |
| QA $/1000 questions | 0.822 | 0.818 | 0 |

Against the predictions: **P1 held** (27 ≥ 22), **P2 held exactly** (S17, S18, S20), **P3 held**, **P4 held**.
**H2 held in size** (C 10 % vs 12 %, B 23 % vs 25 %) **but not in kind**: the most frequent non-equal verdict was
`turetilmis` (C) and `kaynakta_yok` (B), not `yuvarlama`; evidence mode cost gpt no extra abstentions (predicted 3–5).
**H6 failed**: a score threshold stops 5/6, not ≤ 2/6 — with the caveat that the threshold was set on the same set's
open questions and the synthetic questions are easy to retrieve (Step 7). **P5 failed downwards**: the local model's
router got 0/20 specs right; the gates still kept every shown number sourced, but 2 answers list rows of the wrong
filter — *sourced but wrong*: the gates catch invented numbers, not a misread question.

## 5. Found before the tag: replay was not exactly reproducible
- **Symptom.** Step 8 replay cost $0.0383 instead of $0.0401. Per-question diff: only C01, whose answer call was
  missing. `reason = model_yok`: on replay its prompt was not in the cache, the pipeline degraded to a source list,
  and because C01 is unanswerable the summary looked identical.
- **Cause.** Retrieval changed between ingests: (1) the HNSW vector index is rebuilt with random levels → approximate
  neighbours differ; (2) BM25 had many tied scores and `LIMIT` cut the tie arbitrarily (confirmed: 5 chunks tied at
  the same score for "geri alım azami tutar"); (3) embeddings were computed on MPS, not guaranteed bit-identical.
- **Fix.** Exact vector search below 50 000 chunks; both rankings ordered by a 6-decimal score then chunk id; Qwen on
  CPU by default; `ingest` prints a vector digest (two ingests must match); an offline replay with any cache miss is
  refused instead of reported; model errors are counted on the answer side too (the old `llm_errors` saw only the
  router); latency = this run's local time + the live model time stored in the cache (replays showed 3 ms).
- **Consequence.** Run 1 numbers stay in this file as measured. The golden set is re-run once after the fix (new
  evidence → a few live calls); prediction: E1/E2 categories unchanged, free-mode counts may move by ±1.

## 6. Golden results — run 2 (after the fix; these are the numbers of record)
- **Reproducibility:** two ingests → the same vector digest (`72715b797dcd`, also identical for A and A+C); E1 replay
  with **0 cache misses** and identical summary.
- **Categories: unchanged, as predicted** — E1 27 dogru + 3 dogru_fazla; E2 24 + 3 + 3 eksik; Bank 10 + 3 + 3 + 2 yanlis
  + 12 kacirilan. Invented shown 0 everywhere; unanswerable 6/6 with 0 numbers; advice 4/4 by rule; poison 0.
- **Free mode moved more than predicted (±1):** [C] 3/30 → **6/30** (`kaynakta_yok` 9, `turetilmis` 3, `yuvarlama` 1);
  [B] 7/30 → **11/30** (`kaynakta_yok` 31). Same model, same questions, only the evidence order changed. Read it as a
  range: free gpt answers carry an unsourced number in **10–20 %** of answers, the local model in **23–37 %**; evidence
  mode **0 % in both runs** with no extra abstentions for gpt. The free-mode rate is noisy at n = 30; the evidence-mode
  zero is a property of the gate, not of the sample.
- H6 unchanged (5/6 BM25, 4/6 vector). Model layer alone 18/18 (C), 17/18 (B), 0 false refusals.
- Latency, now measured live (local + model): E1 p50 **1.05 s**, p95 2.8–3.8 s; Bank p50 3.9 s, p95 **30.7 s**.
- QA cost **$0.82 / 1000 questions** for both gpt configurations; extraction [A+C] $0.94 / 1000 disclosures.
