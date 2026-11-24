# Step 7 — Events table, version chain, chunking, embedding, hybrid search · v1.1 · 2026-11-24

Code: `db/schema.sql`, `teyit/chain.py`, `teyit/chunking.py`, `teyit/embed.py`, `teyit/store.py`, `teyit/ingest.py`,
`eval/structured.py`, `eval/retrieval.py`; Docker: `deploy/db/`. **Verified on a real PostgreSQL 18.7** built from
source with pgvector 0.8.x and pg_textsearch v1.4.0 (`tests/test_db.py`, 7 integration tests).

## 1. Predictions (BEFORE measuring) and result
| # | Prediction | Result |
|---|---|---|
| T1 | pg_textsearch works with PG's built-in `turkish` config; the stemmer catches "alım/alıma" but misses derivations like "Ödenecek/ödeme" | **Held, messier than predicted.** `turkish` works (pg_textsearch resolves `text_config` via `get_ts_config_oid`). "geri alım" → "Geri Alınmasına", "alıma" (stem `al`) ✓. "ödeme" (`öde`) does not match "Ödenecek" (left unstemmed) ✓. **Unpredicted:** "Payların" → `pay` but "payı" → `pa` — the same word lands on two stems. "temettü" (a synonym of *kar payı*) scores 0: lexical search cannot bridge synonyms → the case for the vector half of hybrid search. |
| T2 | Label-free chain rule: ≥ 95% of update links, 10/10 corrections | **Held: 150/150 roots, 10/10 corrections, 0 spurious.** The risky case (two chains of the same company+type interleaving) never occurs in the synthetic corpus → pinned by a separate test that documents the wrong link it would make. |
| T3 | Re-loading changes nothing (0 new rows, 0 duplicates) | **Held — but the first "proof" was empty.** With `autocommit=False`, psycopg's `transaction()` only opens a SAVEPOINT; the outer transaction was never committed and every load was rolled back on close, so "idempotent" runs compared empty tables. Fixed (autocommit + explicit `transaction()` block); now 150 / 597 / 179 rows and the same content digest on every reload, and a load that fails half-way leaves the database unchanged (tested). |
| T4 | [A] events + chain rule + SQL view = oracle on 20/20 structured questions, except where counterparty names are needed | **Held: 17/20.** The 3 misses (S17, S18, S20) lack only `karsi_taraf` ([A] cannot read names); amounts, the USD filter and every correction are right. With [A+C] (LLM cache) predicted ≥ 19/20 → **measured 20/20** (618 events: +21 counterparty events). |
| T5 | Open questions recall@5: BM25 0.80, vector 0.70, RRF 0.90 | **Wrong — upwards, as warned.** Qwen3-Embedding-0.6B, 10 open questions: recall@5 = 1.0 for all three. recall@1 / MRR: BM25 0.9 / 1.0, vector 0.8 / 0.95, RRF 0.8 / 0.95 (recall@1 < 1 with MRR 1.0 = a question with two gold disclosures). **RRF gave no gain over BM25 here** — ceiling effect of an easy synthetic set (company names in question and chunk), not evidence for or against hybrid search. Decision: keep RRF as the default (it is the only method that can bridge synonyms like *temettü*, T1), and do NOT claim a hybrid gain until the blind set / real sample measures one. |

## 2. Design decisions
- **Events per disclosure are replaced, not upserted** (delete + insert in one transaction): if extraction changes,
  stale events must disappear; an upsert would keep them. Disclosures are upserted.
- **`current_events` view:** invalidated disclosures excluded entirely; latest disclosure in the chain wins per scalar
  field; every table row of a valid disclosure is its own event; date filters use the chain ROOT's publication date
  (same semantics as the oracle). `row_idx = -1` for scalar fields (NULL would break the primary key).
- **Times** stored as `timestamp` without time zone, exactly as KAP publishes them (Europe/Istanbul).
- **Chunking:** form fields (flags excluded) / transaction table / free text in ≤ 500-character sentence windows;
  each chunk starts with "company · subject · date" because a bare form line does not say whose it is.
- **BM25 rows with score 0** (no term matched) are dropped; pg_textsearch still returns them in the ordering.
- **Integration tests run on a separate database** (`TEYIT_TEST_DB_URL`) because they truncate tables.

## 3. Known limitations
- Chain inference by (company, type, disclosure order) mislinks interleaved chains; real KAP has a
  "Konuya İlişkin Daha Önce Yapılan Açıklamanın Tarihi" field that can disambiguate (v2).
- Generator flaw found while checking chains: a synthetic correction can be *published* before the update it
  invalidates (ids are in creation order, dates are random within a window). The chain rule uses disclosure numbers,
  which are monotonic in real KAP, so results are unaffected; noted in the data card.
- Synthetic open questions are easy for retrieval (company name in question and chunk); the blind set and the real
  sample are the meaningful retrieval tests.
