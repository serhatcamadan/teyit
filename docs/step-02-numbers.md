# Step 2 — Turkish number normaliser + NUMBER GATE · v1.1 · 2026-11-24

Code: `teyit/numbers_tr.py` (`extract_numbers`), `teyit/gate.py` (`number_gate`).

## 1. Predictions (BEFORE measuring)
| # | Prediction |
|---|---|
| T1 | The whole trap list parses correctly; the only exception is the ambiguous single group (`1.250`), carried with two candidates. |
| T2 | Mutation: value mutations caught 100%, unit mutations ≥ 90%. |
| T3 | Zero false alarms on correct equivalent phrasings (scale words, `yüzde`/`%`, date formats). |
| T4 | Derived `%233,33` is classified as "derived", not "not in source"; it does not pass the gate. |

## 2. Result
| # | Result | Measurement |
|---|---|---|
| T1 | **Held (1 bug fixed)** | 25 traps + date/time/ISIN/year-range tests pass. First run: the `(` before the unit in `25.000.000 (Nominal TL)` was not recognised → fixed. |
| T2 | **Did not hold without citations → design changed** | Uncited: value mutations **24/25** (digit 10/11). The miss: "max amount **4 billion** TL". 4 billion exists in the sources, but in the **capital** disclosure. The gate verified the number *exists in the evidence*, not that it is in the *right* evidence. Cited (v1.1): **25/25**, 100% across 20 seeds. Unit 4/4. |
| T3 | **Held** | 9 equivalent answers + 6 cited answers: 0 false alarms. |
| T4 | **Held** | `%233,33` → `turetilmis` (derived); `%85` (net/gross) → `turetilmis`. |

## 3. Decisions
1. **Citation scope (v1.1).** Numbers in a sentence carrying `[kaynak:ID]` are looked up only in that source's quote.
   Unknown ID → `kaynakta_yok` (fabricated citations are caught too). Consequence: **evidence mode will require a
   citation per sentence** (Step 8). Uncited sentences can still pass, but are flagged `atifli=False` and counted.
2. **Only `esit` (equal) passes the gate.** `yuvarlama` (rounding) and `turetilmis` (derived) are rejected but counted
   **separately** in H2: "the free summary invents numbers" is claimed only with `kaynakta_yok` + `birim_uyusmaz`;
   rounding/derivation reported on their own row (fair comparison).
3. **Ambiguous single group** (`1.250`): two candidates; the gate accepts either. Cost: `1,25` and `1.250` cannot be
   told apart. KAP form amounts have many groups, so practical impact should be low; measured on real fields later.
4. **Unit vocabulary** extended from the roadmap's {TL, nominal_TL, count, percent, USD, EUR} with **date, year, none**.
   `-` is never a minus sign (negative amounts out of scope in v1).

## 4. Known limitations (go to the README)
- If a source number has no unit of its own, the unit is verified from hints in the quote. If the quote contains both
  "TL" and "nominal TL", a unitless number cannot be disambiguated → lenient acceptance. Once the Step 5 form parser
  provides units per field, this path is left only for free text.
- Citation scope is sentence-level; two citations in one sentence search both sources together.
- The derivation detector only looks at simple two-number operations (+, −, ×, ÷, %, % change); ≤ 40 numbers per quote.

## 5. Carried to Step 3
The synthetic generator uses the **inverse** of this module: it writes disclosures with the same format variety
(`( X Nominal TL)`, `X-TL`, `(TL) X`, scale words) and takes the (value, unit) labels from generation →
`extract_numbers` is also validated by a round-trip test on the synthetic corpus.
