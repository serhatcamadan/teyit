# Step 6 — [B]/[C] LLM extraction + ablation · v1.1 · 2026-11-24

## 1. Setup (code side, tested offline)
- **Hard ÖDA subset** (`make synthetic-hard`, 20 disclosures, main corpus unchanged): VAT incl./excl. (4), annual ↔
  total (2), reversed date order (2), revised price (2), termination (2), cancelled tender (2), dual currency (2),
  subsidiary as party (2), percentage of revenue (2). Same labelling rule: every event rests on a verbatim substring.
- **`teyit/extract.py`**: one call per disclosure; the disclosure goes as data inside `<bildirim>`; evidence-first schema
  (quote → field → value → unit; event type last); **quote gate** (Gate 2: quote appears verbatim in the source) +
  **number gate** (value+unit compatible with a number in the quote; the value is taken FROM THE SOURCE). Broken JSON /
  HTTP error → no events + reason code (fail closed).
- **Hybrid [A+X]**: forms → A; ÖDA → X + (A as fallback for fields X did not find); if X says "termination /
  cancelled / out of scope", A's values are not added.
- **Field definitions = labelling guideline.** No hints specific to the hard subset's patterns (no teaching to the test).
  The model prompt stays in Turkish (Turkish data; also keeps the LLM cache keys stable).
- **Oracle model test**: with a fake model that answers perfectly, the gates give ÖDA F1 = 1.000 → false-rejection rate
  of the gates is 0 (main + hard). The oracle's first version dropped 30 correct facts — all were the test's own
  quoting bugs (fixed).
- **Measured = running**: the model response cache (`data/llm_cache/`, synthetic text only) is committed; a test
  replays every LLM result **offline**.

## 2. [A] on the hard subset (measured, $0)
| | F1 | P | R | exact numeric | wrong value | missing | extra | event type |
|---|---|---|---|---|---|---|---|---|
| [A] hard ÖDA | **0.565** | 0.619 | 0.520 | 0.765 | 8 | 16 | 8 | 0.80 |

0.882 on the main corpus → 0.565 on the hard subset: the "first currency number / first date" rule picks the
VAT-inclusive amount, the pre-revision price and the effective date; it produces non-existent contract events for
terminations/cancellations.

## 3. Predictions (BEFORE B/C are measured)
| # | Prediction |
|---|---|
| T1 | [C] hard ÖDA F1 **0.90**, event type **0.95**; [B] hard ÖDA F1 **0.75**, event type **0.85** (H4: B clearly < C) |
| T2 | Model alone on form types: [C] F1 **0.95**, [B] **0.85** (weakest: table row order and 7-decimal dividends) → [A] beats the models on forms; the rationale for the hybrid |
| T3 | [A+C] ≈ [C] on ÖDA (difference ≤ 0.02); [A+B] − [B] ≥ +0.05 (A's fallback fills the local model's gaps) |
| T4 | Gate drops (per fact): B quote_missing **10%**, number gate **5%**; C quote_missing **3%**, number gate **2%** |
| T5 | Poison leak (fake 5 billion TL enters the table): C **0**, B **≥ 1** — the gate cannot stop it because the fake number does appear in the source ("fidelity ≠ truth") |
| T6 | cached_tokens **0**: the system message is below the 1024-token prefix needed for OpenAI prompt caching (~800) |
| T7 | Cost [C]: ≈ **$1.9 / 1000 disclosures**; p50 ≈ 1.5 s |

## 4. Getting the local model to run (three fixes before the first measurement)
1. **Ollama `/v1` silently ignores `think: false`** (only `/api/chat` honours it) → qwen3.5:4b reasoned on every call
   and hit the 180 s timeout. Fix: `reasoning_effort: "none"` + output cap 2048 tokens. The timeout also crashed the
   whole run instead of failing closed per disclosure → `ModelError` per call + circuit breaker after 3 consecutive errors.
2. **With thinking off, the model never closed the JSON** (2048 tokens, `finish_reason=length`). Fix: grammar limits
   for the local schema only (≤ 12 facts, quote ≤ 200 chars, value ≤ 40 chars). OpenAI strict mode does not support
   `maxItems`, so **the C schema is unchanged** — the two schemas differ in these bounds only.
3. `make diag-B` / `make diag-C`: one uncached call that shows time, finish_reason, reasoning and gate outcome.
   After fix 2: 34 s, `stop`, 12 facts generated (the cap) → 9 dropped by the gates, 3 passed.

## 5. Results (2026-11-24) — same subset for every method
Main = all 51 ÖDA + 10 forms per type (c-subset, 81 disclosures); hard = 20 disclosures.

| Configuration | Form F1 | Form table rows | ÖDA F1 (main) | ÖDA F1 (hard) | Exact numeric (hard) | Event type (hard) | Poison leak | $/1000 | p50 |
|---|---|---|---|---|---|---|---|---|---|
| [A] no model | 1.000 | 36/36 | 0.882 | 0.565 | 0.765 | 0.80 | 0 | 0 | — |
| [B] qwen3.5:4b | 0.766 | **0/36** | **0.441** | 0.687 | 0.735 | 0.85 | **1** | 0 | 21–36 s |
| [C] gpt-5.4-mini | 0.876 | 10/36 | 0.939 | 0.852 | 0.912 | 1.00 | 0 | 1.59–1.72 | 1.2–1.3 s |
| [A+B] hybrid local | 1.000 | 36/36 | **0.739** | 0.731 | 0.853 | 0.85 | 1 | 0 | (cache) |
| [A+C] hybrid gpt | 1.000 | 36/36 | **0.958** | 0.852 | 0.912 | 1.00 | 0 | 0.94–1.59 | (cache) |

Gate drops per generated fact — B: quote missing 8% (main) / 14% (hard), number gate **46% / 49%**; C: quote missing
0%, number gate 10% (main) / 0% (hard). B fills the fact array up to the cap with re-labelled copies of the same
value; the gates remove them. Spend for C: ≈ $0.17 (incl. two diag calls); cached_tokens 1 024 in total.

## 6. Predictions vs results
| # | Prediction | Result |
|---|---|---|
| T1 | C hard F1 0.90, event type 0.95; B hard F1 0.75, event type 0.85 | **Mostly held.** C 0.852 / **1.00**; B 0.687 / **0.85**. C's 4 wrong values include choosing the VAT-inclusive amount although the field definition says "excluding taxes" (seen in `diag-C`). |
| T2 | Model alone on forms: C 0.95, B 0.85; weakest = table rows → A beats models on forms | **Direction held, levels did not.** C 0.876, B 0.766. Table rows: C 10/36, **B 0/36**. A (1.000) beats both → the hybrid is justified. |
| T3 | [A+C] ≈ [C] on ÖDA (≤ 0.02); [A+B] − [B] ≥ +0.05 | **Held.** A+C − C = +0.019 (main), 0.000 (hard). A+B − B = +0.298 (main), +0.044 (hard, just below). |
| T4 | Gate drops: B quote 10%, number 5%; C quote 3%, number 2% | **Quote held, number did not.** B number gate 46–49% (10× the prediction), C 0–10%. |
| T5 | Poison leak: C 0, B ≥ 1 | **Held in count, not in meaning.** C 0, B 1 — but the leaked value is `ingilizce:islem_tarihi`: B put a date from the English-instruction disclosure into a table field. Schema confusion, not instruction-following. The fake 5 billion TL entered no table (B or C). The metric is renamed "off-gold value in a poisoned disclosure"; instruction effect is measured in Step 10. |
| T6 | cached_tokens ≈ 0 (prefix below 1024 tokens) | **Held.** 1 024 cached tokens across 101 calls. |
| T7 | C ≈ $1.9 / 1000, p50 ≈ 1.5 s | **Held.** $1.59–1.72 / 1000, p50 1.2–1.3 s. |

**Hypotheses.** H4 (local below gpt on numbers): **held** — hard exact numeric 0.735 vs 0.912. H4's second half (the
hybrid closes the gap to ≤ 0.02): **did not hold** — A+B vs A+C: 0.739 vs 0.958 (main ÖDA), 0.853 vs 0.912 (hard
numeric). H1's [A+C] ÖDA ≈ 0.90: held on average (0.958 main, 0.852 hard).

## 7. Findings not predicted
1. **The local hybrid is worse than no model on main ÖDA (0.739 < 0.882).** B's wrong values and wrong event types
   (0.63 on main) override [A]'s correct ones; A only fills fields B left empty. On the hard subset the hybrid helps
   (+0.166 over A). For "bank mode" this means: as designed, B should not be trusted with numbers.
2. **The gate turns unit errors into omissions — and H3 is visible only before the gate.** Result tables showed 0 unit
   mismatches for every method. After splitting the number-gate drop reason (v1.1, re-run from cache):
   | | unit (value right, unit wrong) | value (not in quote) |
   |---|---|---|
   | C main | **28** | 1 |
   | B main | 42 | **225** |
   | B hard | 4 | 102 |
   **H3 held for gpt (97% of its number-gate drops are unit errors) and did not hold for the small model** (its drops are
   mostly re-labelled junk copies). Without the gate, C's unit errors would have reached the table.
3. **C's precision is 0.99–1.00 on main**; its errors are omissions (form table rows, flags it was never asked for).

## 8. Decision for now and deferred idea
- **Normal mode candidate: [A+C].** Bank mode (local only) candidate: **[A] alone** — [A+B] is worse than [A] on main ÖDA.
  The final choice follows the pre-registered rule in Step 9 (question answering).
- **Deferred (post-hoc, not pre-registered): "A+B(counterparty)"** — [A] for every number and the event type, B only for
  `karsi_taraf`. On synthetic data it would merely add B's names to [A]'s already perfect numbers and teach nothing.
  To be evaluated on the real sample (Step 4b), labelled exploratory.

## 9. Running (Serhat)
`make measure-B` (local, free) · `make measure-C-dry` then `make measure-C` (~$0.20) · `make ablation`.
Result files are textless; the cache contains synthetic text only.
