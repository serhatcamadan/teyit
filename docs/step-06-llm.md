# Step 6 — [B]/[C] LLM extraction + ablation · v1 · 2026-11-24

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

## 4. Running (Serhat)
`make measure-B` (local, free) · `make measure-C-dry` then `make measure-C` (~$0.20) · `make ablation`.
Result files are textless; the cache contains synthetic text only.
