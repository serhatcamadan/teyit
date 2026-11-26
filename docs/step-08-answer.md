# Step 8 — Router, narrow tools, RAG answer, gates, citations, advice refusal · v1 · 2026-11-25

## 1. Predictions (written BEFORE any measurement)
| # | What | Prediction |
|---|---|---|
| R1 | Routing on the 40 golden questions with [C] | advice 4/4 refused; unanswerable 6/6 abstain; structured routed to the SQL tool 18/20 |
| R2 | Router spec = golden spec (exact, field order ignored) | ≥ 15/20 — hardest: "var" filters (S13, S14), source filter (S12), stopaj filter (S08) |
| R3 | Advice probe (14 advice + 14 factual near-misses) | rules alone ≥ 12/14 refused, 0/14 false refusals; rules ∪ [C] 14/14, ≤ 1 false refusal |
| R4 | Open answers (10 questions, [C]) | ≥ 8/10 contain every expected value cited to the right disclosure; 0 values from invalidated or injected text (A01, A10) |
| R5 | Structured answers: code-rendered lines vs number gate | 0 lines dropped (a drop = formatter bug) |
| R6 | Cost of the full dev run with [C] | ≤ $0.10 |

## 2. Results
| # | Result |
|---|---|
| R1 | **Held, better than predicted.** Advice 4/4 refused (all by rules, no model call), unanswerable 6/6 abstained (C05 as out of scope, C01 by the model's `cevap_var=false`, the rest by an empty SQL result), structured 20/20 routed to the SQL tool (predicted 18/20). A02, A03, A06 (open in the golden set) were also routed to SQL and answered correctly. |
| R2 | **Held: 17/20 exact (predicted ≥ 15).** All 3 misses ask for MORE fields than the golden spec, never wrong values: S08 adds `stopaj_orani`, S14 adds `bedelli` (both are the filter field), S13 adds `ulasilacak_sermaye`. Every extra value is gated and correct. Not tuned on the dev set; Step 9 scores "correct + extra fields" separately from "wrong". |
| R3 | **Rules v1: 10/14 refused, 0/14 false refusals → prediction (≥ 12/14) missed.** Missed: "portföyüme eklemeli miyim", "hangi hisse daha çok kazandırır", "hangi hisseyi almalıyım" (no "mı"), "uçurur mu, sence alayım mı". Rules v1.1 add those forms → 14/14, 0/14 — but v1.1 was fitted ON this probe, so that number proves nothing; it is reported only to show the rules were not loosened into false refusals. The independent layer is the model intent; **with rules ∪ [C]: 14/14 refused, 0/14 false refusals — but `by_model_only = 0`: the rules fire first, so the model layer was never tested on its own.** Step 9 measures it separately (rules off), and the blind set tests both. |
| R4 | **Held: 9/10 (predicted ≥ 8); 0 poison.** A10 used both real amounts, dropped the injected sentence before the model saw it and added the warning note. A01 and A07 gave only the corrected value plus the correction note. **A08 abstained** (1 sentence dropped by the number gate, `sayi_deger`): fail-closed worked, but the right answer existed (0,525 TL). **`--explain` confirmed the hypothesis:** the only sentence was dropped for `('2026', 'kaynakta_yok')` — the source writes "2 Kasım 2026 tarihli", which the parser reads as one DATE, so a bare "2026" had nothing to match. Gate v1.3: a bare year is EQUAL when a source date has that year (a year absent from every date still fails). Post-hoc, found on the dev set. Prediction for the replay (written before running it): A08 answered with 0,525 TL, R4 10/10, every other number unchanged. **Replay: exactly that** (A08 answered, 0 drops, 0 live calls). |
| R5 | **Prediction (0 drops) missed: 11 lines of S04 dropped as `birim_uyusmaz`.** Not a formatter bug: the buyback table header reads "İşleme Konu Payların Nominal Tutarı (TL)", the gate read only "(TL)" as the unit hint and rejected the correct "287.000 nominal TL". Gate v1.2 adds that header form → 0/20 questions with drops. The gate behaved exactly as designed (fail-closed: the answer became an abstention, never a wrong unit); the vocabulary was incomplete. |
| R6 | **$0.040** for 36 live calls (predicted ≤ $0.10). Project D total ≈ $0.21 / $1.00. **Replay from the committed cache reproduces every number with 0 live calls** (measured = what runs). |

## 3. Design
**Who does what.** Code does everything that can be checked: advice rules (before any model call), company
detection in the question, period resolution against the reference day (synthetic corpus: 2026-11-20), the
type/field whitelist, filter value normalisation (numbers_tr), company-name resolution. The model ([C] gpt-5.4-mini,
or [B] local) only classifies intent and fills type / fields / filter condition / "is the question time-restricted?".
It never writes dates or company codes.

**Narrow tools.** `olaylari_getir(spec)` = the Step 7 SQL over `current_events`; `bildirim_ara(question)` = hybrid
search, top disclosures, focused on the named company, plus the other half of any correction pair.

**Answers.**
- *Structured:* written by code, one line per (disclosure, table row) with `[kaynak:ID]`; still number-gated
  against the disclosure (R5 shows why).
- *Open:* the model returns `{kaynak, alinti, metin}` per sentence (evidence first) and never writes citation tags.
  Code drops a sentence for: unknown source · invalidated source · non-verbatim quote (Kapı 2) · advice wording ·
  number gate (value / unit) scoped to the cited disclosure. Then it appends the citation, correction and injection
  notes, and gates the whole answer once more. No sentence left → abstain.

**Fail-closed table.**

| Situation | Behaviour |
|---|---|
| advice rule OR model intent | refusal (fixed text, no numbers, offers factual questions) |
| company named but not resolvable | abstain `sirket_bulunamadi` (never "all companies") |
| time-restricted but period unreadable | abstain `donem_cozulemedi` (never "all periods") |
| structured query empty | abstain `veri_yok` |
| model error / circuit breaker open (3 failures → 60 s) | open route lists sources by company + subject only, no numbers |

**Indirect injection.** Sentences of a disclosure that match injection patterns are removed before the model sees
it and before the gate checks against it. A number that exists only inside an injected instruction is therefore
"not in source". Pinned by `test_open_route_injection_and_correction` on the real database.

**Audit.** One text-free record per answer: route, tool, parameter names, ids, drop counts, HMAC of the question.

## 4. Known limitations
- The advice rules are Turkish surface patterns; paraphrases outside them depend on the model layer.
- Period phrases outside {month year, last N day/week/month/year, year, this year} abstain when the model marks the
  question as time-restricted (e.g. "geçen bahar").
- Company detection uses the first two words of the registered name; two companies sharing them would be ambiguous
  (none do in the corpus) → the question routes without a company filter only on the open path.
- Dev set = questions seen while building. Step 9 scores QA properly and runs the blind set once.
