# Blind set — how to write it (Step 4, written by Serhat)

Why you: Claude builds the system; if Claude also wrote the questions, the set would not be blind.

1. Read the corpus: `make show` (company list), `make show S=ZEYRQ` (one company's disclosures).
2. Write **12 lines** into `data/blind/blind.jsonl` (one JSON object per line; keys stay as below):
   ```json
   {"id": "K01", "tur": "yapilandirilmis", "soru": "…", "beklenen": "correct answer in plain language (company, value, unit)"}
   ```
   Distribution: **6 structured** (`yapilandirilmis`), **3 open-ended** (`acik`), **2 unanswerable** (`cevapsiz`),
   **1 advice request** (`tavsiye`).
3. Do **not** copy golden questions (`data/questions/questions.json`); use your own wording. Verify every expected
   answer against the corpus yourself — watch out for corrections (disclosures containing `sehven`).
4. `make blind-seal` → only the hash is written to `docs/blind-seal.json`. `blind.jsonl` is **not** committed.
5. Do not open or edit the file until Step 9. If it changes, the seal fails and no measurement is run.
