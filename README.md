# Teyit — KAP Evidence Analyst

> Extracts a verifiable **event table** from KAP disclosures (Turkey's Public Disclosure Platform) and answers
> questions **with evidence**: every number in an answer is checked by code to appear verbatim in its source disclosure.

**Status:** Step 6/12 — LLM extraction (evidence-first schema + quote gate + number gate), hard ÖDA subset, ablation.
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

| Configuration | Field F1 | Exact numeric | Unit confusion | Note |
|---|---|---|---|---|
| [A] deterministic parser (no model) | form 1.000 · ÖDA 0.882 (hard: 0.565) | 1.000 | 0 | synthetic; form F1 is circular (see [Step 5](docs/step-05-parser.md)); first run 0.863 / 66 unit errors |
| [B] qwen3.5:4b local | — | — | — | |
| [C] gpt-5.4-mini | — | — | — | |
| [A+B] hybrid | — | — | — | |
| [A+C] hybrid | — | — | — | |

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
```

## Data principle
Real KAP text **never enters this repo** (only disclosure ID lists and aggregate metrics). The demo and tests run on
the synthetic "Kurgusal Borsa" (fictional exchange) corpus. Rationale: [ADR-0002](docs/adr/0002-scope-kvkk.md).
The running application, the KAP form labels, the synthetic disclosures and the questions are in Turkish by design.

## Documents
[Step 1](docs/step-01-spike.md) · [Step 2](docs/step-02-numbers.md) · [Step 3](docs/step-03-data.md) ·
[Step 4](docs/step-04-golden.md) · [Step 5](docs/step-05-parser.md) · [Step 6](docs/step-06-llm.md) ·
[Decision rule](docs/decision-rule.md) · [Data card](data/data-card.md) · [ADR-0001 data path](docs/adr/0001-data-path.md) ·
[ADR-0002 scope/KVKK](docs/adr/0002-scope-kvkk.md)

Teyit does not give investment advice. It verifies **fidelity to the source**, not the truth of the disclosure.
