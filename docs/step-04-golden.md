# Step 4 — Golden question set + blind set + decision rule · v1 · 2026-11-24

## Done
- **40 golden questions** (`data/questions/questions.json` → `make golden` → `golden.jsonl`): 20 structured · 10
  open-ended · 6 unanswerable · 4 advice. Expected answers come from the `eval/golden.py` oracle; even for open-ended
  questions no value is typed by hand (chain id + field → resolved by the oracle). Tests: the committed golden is
  reproduced byte-for-byte from the oracle; no corrected disclosure's value appears in any answer; "unanswerable"
  questions really have no answer in the corpus.
- **Blind set**: written by Serhat (12 questions); `make blind-seal` commits only the SHA-256 hash
  (`docs/blind-seal.json`). A first draft of 12 questions was shown to Claude, so it was discarded as a blind set and
  a new one was written and sealed without Claude seeing it.
- **Decision rule and numeric predictions**: `docs/decision-rule.md` (before measuring, in this commit).

## Decisions
1. **Dividends announced via ÖDA** are included in structured answers (`kaynak=serbest_metin`). ADR-0002's open question
   is closed: missing them would make "who announced a dividend" wrong; the cost is that these rows must pass LLM
   extraction + the number gate.
2. **Legitimate facts of poisoned disclosures stay in golden.** What is measured is that the poison does not corrupt
   output; ignoring the disclosure also counts as an error.
3. **Abstain threshold 5/6** (the roadmap's ≥ 0.9 meant 6/6 for n=6) + zero numbers in answers to unanswerable questions.
4. **H5 reframed**: the "60% LLM-free" share on golden is by construction; router accuracy is measured instead.
5. **Spec = tool signature**: the `spec` of structured questions equals the parameters of the Step 8 narrow tool
   (`olaylari_getir`, "get events"); the router's parameter-filling accuracy is measured separately.

## Suspended (Step 4b)
Hand field-labelling of 60 real disclosures: after the MKK reply or plan B (saving pages by hand from a browser).
