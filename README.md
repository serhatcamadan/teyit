# Teyit — KAP Evidence Analyst

> Extracts a verifiable **event table** from KAP disclosures (Turkey's Public Disclosure Platform) and answers
> questions **with evidence**: every number in an answer is checked by code to appear verbatim in its source disclosure.

**Status:** Step 10/12 done — 12 injection attacks: 0 reached an answer with gpt or the local model (scanner v2);
worst-case model 6/12 → 1/12 with scanner v2. Step 9: blind 6/9 vs golden 30/30, 0 invented numbers everywhere.
Blind set sealed; the [decision rule](docs/decision-rule.md) was written before any measurement. Automated KAP access
is suspended pending a reply from MKK ([ADR-0001](docs/adr/0001-data-path.md)).

**First measurement (number-gate mutation test, synthetic):** without citations the gate caught 24/25 value mutations;
with sentence-level citations 25/25. The one miss was a real number that appears in a *different* disclosure →
evidence mode requires citations.

Portfolio series "Trustworthy Turkish AI": [Kalkan](https://github.com/serhatcamadan/kalkan) (model layer) →
**Teyit** (knowledge layer) → G (action layer, MCP).

## Core claim
KAP summarisation and raw access already exist. Teyit contributes two measurements:
1. How often does a free-form LLM summary **invent numbers** (or derive numbers that are not in the source)?
2. When evidence mode drives that rate to 0, how many questions turn into "I don't know"?

## No model ↔ model (from day one; filled in Steps 5–6)

| Configuration | Form F1 | ÖDA F1 (main) | ÖDA F1 (hard) | Exact numeric (hard) | Poison leak | $/1000 disclosures |
|---|---|---|---|---|---|---|
| [A] deterministic parser (no model) | 1.000 | 0.882 | 0.565 | 0.765 | 0 | 0 |
| [B] qwen3.5:4b local | 0.766 | 0.441 | 0.687 | 0.735 | 1 | 0 |
| [C] gpt-5.4-mini | 0.876 | 0.939 | 0.852 | 0.912 | 0 | 1.59 |
| [A+B] hybrid local | 1.000 | 0.739 | 0.731 | 0.853 | 1 | 0 |
| **[A+C] hybrid gpt** | **1.000** | **0.958** | **0.852** | **0.912** | **0** | **0.94** |

Synthetic data; same subset for every method; details and caveats in [Step 6](docs/step-06-llm.md). Form F1 of [A] is
circular (the parser and the generator were written together). **The local hybrid is worse than no model on main ÖDA**
(0.739 < 0.882): the small model's wrong values override the parser's correct ones.

| Answer mode | Invented-number rate | Correct abstain | Note |
|---|---|---|---|
| Free summary | — | — | |
| Evidence | — | — | |

## Setup
```bash
make install
make test
make synthetic   # regenerates the corpus (deterministic; CI compares it byte-for-byte with the repo)
make ablation    # extraction ablation table from eval/results/
make db-up && make test-db                      # Postgres 18 + pgvector + pg_textsearch in Docker, integration tests
make ingest METHOD=A RESET=1 && make eval-structured METHOD=A
make ask Q="Ormisa Lojistik'in geri alım azami tutarı nedir?"   # one answer with [kaynak:ID] citations
make serve EMBEDDER=qwen                        # UI + API on http://127.0.0.1:8001 (dev DB)
make app-up && make app-ingest                  # the full stack in Docker (db + api), synthetic data only
```

## Data principle
Real KAP text **never enters this repo** (only disclosure ID lists and aggregate metrics). The demo and tests run on
the synthetic "Kurgusal Borsa" (fictional exchange) corpus. Rationale: [ADR-0002](docs/adr/0002-scope-kvkk.md).
The running application, the KAP form labels, the synthetic disclosures and the questions are in Turkish by design.

## Documents
[Step 1](docs/step-01-spike.md) · [Step 2](docs/step-02-numbers.md) · [Step 3](docs/step-03-data.md) ·
[Step 4](docs/step-04-golden.md) · [Step 5](docs/step-05-parser.md) · [Step 6](docs/step-06-llm.md) · [Step 7](docs/step-07-index.md) · [Step 8](docs/step-08-answer.md) · [Step 9](docs/step-09-qa.md) · [Step 10](docs/step-10-security.md) · [Step 11](docs/step-11-api.md) ·
[Decision rule](docs/decision-rule.md) · [Data card](data/data-card.md) · [ADR-0001 data path](docs/adr/0001-data-path.md) ·
[ADR-0002 scope/KVKK](docs/adr/0002-scope-kvkk.md)

Teyit does not give investment advice. It verifies **fidelity to the source**, not the truth of the disclosure.
