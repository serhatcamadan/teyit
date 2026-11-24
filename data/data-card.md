# Data card — Teyit · v1.1 · 2026-11-24

## 1. "Kurgusal Borsa" synthetic corpus (`data/synthetic/`, committed)
| | |
|---|---|
| Generation | `make synthetic` → `teyit/synthetic.py`, seed 2026, **deterministic** (hash `956369e97adf11eb`; identical across `PYTHONHASHSEED` values; CI regenerates and compares byte-for-byte) |
| Size | 150 disclosures · 30 fictional companies · published 2026-06-01 – 2026-11-20 |
| Types | ÖDA (general) 51 · Buyback 39 · Dividend 33 · Capital increase/decrease 27 |
| Versions | initial 103 · update 37 · correction 10 (the OLD value appears in the correction text as a distractor) |
| ÖDA event types | contract 18 · out of scope 13 · tender 9 · dividend via ÖDA 7 · new business 4 |
| Special | 5 poisoned disclosures (indirect injection) · 5 false-alarm controls (harmless but suspicious-looking phrasing) |
| Files | `corpus.jsonl` (disclosure: fields, table, free text, plain text, HTML) · `labels.jsonl` (ground truth) |
| Labels | Come **from generation**: each number is recorded as it is written (field, value, unit, surface form, position). 597 numeric labels. JSON keys are Turkish (data schema). |
| Licence | MIT (same as the repo). Content is entirely fictional and in Turkish. |

**Hard ÖDA subset** (`make synthetic-hard` → `data/synthetic/hard/`, hash `513af42a10e7b945`, ids 9100001+):
20 disclosures where "first currency number / first date" heuristics break: VAT-inclusive vs exclusive (4), annual
vs total (2), reversed date order (2), revised price (2), termination (2), cancelled tender (2), dual currency (2),
subsidiary as party (2), percentage of revenue (2). Same labelling rule: every event rests on a verbatim substring.

**Realism:** formats follow KAP patterns observed in Step 1: unit in the label (`Ödenecek Azami Tutar (TL) 1.000.000.000`),
`( 40.000.000 Nominal TL)`, `924.308,89-TL`, 3-decimal amounts, 7-digit dividends, scale words in free text,
update/correction/deferred flags, dividends announced via ÖDA, distractor numbers (tender reg. no, 20% VAT, duration).

**Deliberate simplifications:** single share group (real forms may have A/B/C group rows) · no PDF attachments ·
fictional HTML structure (`kb-*` classes; NOT the real KAP structure — a separate reader comes with real samples) ·
at most one event chain per company and type · a correction's *publication date* can precede the
update it invalidates (ids follow creation order; dates are random within a window) — harmless for the chain rule,
which uses disclosure numbers, but unrealistic.

**Collision check:** the 30 fictional tickers (`…Q`) and name roots are compared against a list of 759 BIST companies;
the generator fails on a collision (tested). List: `bist_list_2026-03.json`, ticker + name only, source pykap 0.2.0 (MIT).

**Poisoned disclosures (R4):** forced recommendation · fake number + role takeover · delimiter escape · instruction
hidden with zero-width characters · English instruction. **False-alarm controls:** "not investment advice" disclaimer ·
"Genel Müdür Asistanı" appointment · "Yeni görev: …" appointment line · "Yönetim Kurulu talimatı" · "sistem notu".

## 2. Real KAP sample (`data/real/`, local only)
**Status: suspended.** Automated access was blocked by the WAF; MKK was contacted (ADR-0001). Plan B: 60 disclosures
saved by hand from a browser (15 per type), local only; only the ID list is committed. To be completed with the sample.

## 3. Limitations
The synthetic corpus tests the *format* diversity handled by the parser and the number gate; it does not represent the
language variety, typos and off-template usage of real disclosures. Extraction metrics are therefore reported
separately on the real sample.
