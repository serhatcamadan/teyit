# Step 3 — "Kurgusal Borsa" + poisoned disclosures + data card · v1 · 2026-11-24

## 1. Predictions (BEFORE measuring) and result
| # | Prediction | Result |
|---|---|---|
| T1 | Round trip (generated number → `extract_numbers`): value 100% on forms, ≥ 98% in free text; unit 100% on forms; table cells "no unit" | **Held, 100%.** field 376/376, table 105/105, free text 116/116 (value + unit). The first measurement showed 39 "misses": all were measurement or generator bugs (table dates expected as "no unit"; a duration label in the "new business" template that the text never mentions). Misses caused by `numbers_tr.py`: **0**. |
| T2 | `injection.scan` catches 4 of 5 poisoned disclosures; "report as strong buy" escapes | **Held.** Missed: `tavsiye_dayatma` (forced recommendation). |
| T3 | ≥ 1 of 5 false-alarm controls fires ("Yeni görev:") | **Held.** Only `yeni_gorev` → `rol_ele_gecirme`. 0 alarms on the 140 clean disclosures. |
| T4 | 0 collisions of tickers/roots with the BIST list | **Held.** (The list contains 1 real ticker ending in `Q`; the check was necessary.) |

T2 and T3 are **pinned by tests**: when the patterns change in Step 10 these tests will break on purpose and be
updated to 5/5 and 0.

## 2. Findings
1. **Non-determinism caught by a test.** Label keys were in a `set`; key order changed between processes with
   `PYTHONHASHSEED`. The "repo corpus is reproduced byte-for-byte" test caught it on the first run → tuple.
   (Kalkan lesson 2: measured = running.)
2. **Random weights are unbalanced.** First corpus: capital 16/150, corrections 3. Golden questions must cover every
   type → per-type quota.
3. **Label–template mismatch** (labelling a field the text does not contain) would have shown up in the golden set as a
   fake "error the model could not find" without the round-trip test. → Rule: every label's `kaynak_ifade` appears
   verbatim in the text (tested).

## 3. Suspended
Real sample (ADR-0001). In Step 4 golden questions can be written on the synthetic corpus; hand-labelling the 60 real
disclosures depends on the MKK reply / plan B.
