# Step 5 — [A] deterministic parser + extraction evaluation harness · v1.1 · 2026-11-24

Code: `teyit/form_parser.py` (`parse`), `eval/extraction.py`. Results: `eval/results/extraction__A__*.json` (textless).

## 1. Predictions (BEFORE measuring) and result
| # | Prediction | Result |
|---|---|---|
| T1 | Form types, synthetic field F1 ≥ 0.99 (circular; not evidence) | **Did not hold on the first run: 0.863.** 1.000 after the fix. |
| T2 | ÖDA: numeric fields ≥ 0.85, counterparty 0, ÖDA total ≈ 0.70 → the decision rule's "[A] ÖDA ≤ 0.40" will not hold | **Half held.** Numeric fields **1.000** (amount, date, duration, ÖDA dividend), counterparty **0/31**, ÖDA F1 **0.882** (higher than predicted). H1's ÖDA part did not hold on synthetic (0.882 > 0.40), as expected. |
| T3 | Zero unit confusion on synthetic form fields | **Did not hold on the first run: 66** (all dividend gross/net). 0 after the fix. |
| T4 | Fictional HTML reader 150/150 | **Held.** |

## 2. First measurement (v1) — kept
| group | F1 | correct/gold | unit mismatch | missing |
|---|---|---|---|---|
| form | 0.863 | 415/481 | **66** | 0 |
| ÖDA | 0.882 | 116/147 | 0 | 31 |

**Root cause:** the label "**1 TL Nominal Değerli Paya** Ödenecek Nakit Kar Payı - Brüt **(TL)**". v1 saw the word
"nominal" in the label and set the unit to nominal_TL. There, "nominal" qualifies the calculation basis ("cash TL paid
per share with a nominal value of 1 TL"), not the measured quantity. The table header "**Nominal Tutarı** (TL)", on
the other hand, really is a nominal amount. → v1.1: the basis phrase ("N TL nominal değerli pay") is stripped before
unit inference; "nominal" is a unit only as "nominal tutar" / "nominal TL". Regression test added.

**Lesson (first evidence for H3):** even though the same person wrote the generator and the parser, unit confusion
appeared — and 100% of the errors were in this class. H3's claim will be tested on real data as well.

## 3. Baseline (v1.1) — the "no model" row in the README
| group | F1 | P | R | exact numeric | correct/gold | unit mismatch | missing |
|---|---|---|---|---|---|---|---|
| form (fields + table) | 1.000 | 1.000 | 1.000 | 1.000 | 481/481 | 0 | 0 |
| ÖDA free text | 0.882 | 1.000 | 0.789 | 1.000 | 116/147 | 0 | 31 (counterparty only) |
| total | 0.975 | 1.000 | 0.951 | 1.000 | 597/628 | 0 | 31 |

Flag accuracy 1.000 · ÖDA event-type accuracy 1.000 (51 disclosures).

## 4. What these numbers do not prove
1. **Form F1 = 1.000 is circular.** The label dictionary equals the generator's labels. A synonym label not in the
   dictionary is never read (documented by a test). The 60 real disclosures (Step 4b) are decisive.
2. **Synthetic ÖDA is too regular.** Even generic rules like "first currency number = amount" work perfectly on the
   templates. Real ÖDA has several amounts (VAT incl./excl., total/annual), dates (signing/start/end) and relation types.
3. Hence in the Step 6 ablation the LLM's contribution on the main synthetic ÖDA is mostly the **counterparty name**;
   the real ablation is on the hard subset and on real ÖDA.

## 5. Carried to Step 6
- LLM extraction on ÖDA: counterparty + numeric fields; evidence-first schema (quote → field → value), quote gate +
  number gate.
- A **harder** 20-disclosure synthetic ÖDA subset (several amounts, several dates, negations such as "the contract was
  terminated", "the tender was cancelled"), so that [A]'s real limit shows and the gpt budget (~$0.25) is spent where
  it teaches something.
