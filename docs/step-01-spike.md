# Step 1 — Repo skeleton + KAP access spike · v1 · 2026-11-23

## 1. Predictions (written BEFORE measuring)

| # | Prediction |
|---|---|
| T1 | robots.txt allows general crawling and disallows some paths. Terms of use restrict copying/commercial use → confirms "real data stays local". |
| T2 | The new kap.org.tr is rendered with JS (Next.js). Raw HTML lacks the disclosure content; there is a JSON API behind it. |
| T3 | Buyback / dividend / capital-increase disclosures are HTML forms (label→value + table), not PDF. ÖDA is free-text HTML; attachments are PDF. |
| T4 | `pykap` depends on the old site structure and is probably broken; `kap-client` unclear → own client. |
| T5 | pg_textsearch: Timescale BM25 extension, `USING bm25` + `<@>`; still pre-1.0, API may drift. |

## 2. Web verification (2026-11-23) — compared with predictions

| # | Result | Finding |
|---|---|---|
| T1 | **Open** | robots.txt could not be read from this environment (two different tools failed) → to be measured by the local spike (S1). No terms-of-use/legal link in the kap.org.tr footer. Per the CMB (SPK) page on MKK, disclosures are distributed simultaneously via **contracted data vendors** → redistribution is a licensed activity. Decision unchanged: real text never enters the repo/live demo. |
| T2 | **Probably wrong** | `/tr/about/genel-bilgi` is server-rendered. Fetching `/tr/Bildirim/{id}` shows form fields and tables; SSR vs JS not certain → S4 measures it. Extra endpoint: `/tr/api/BildirimPdf/{id}` (PDF dump of the disclosure itself, not an attachment). |
| T3 | **Held (+ important addition)** | Buyback form: header + 3 flags + ~9 fields + transaction table (İşlem Tarihi, Nominal Tutar, Sermayeye Oranı, İşlem Fiyatı…). Dividend: gross/net TL and %, withholding, entitlement/payment/record dates, share group + ISIN. Capital: registered ceiling, current, target, internal-source breakdown. **Addition:** a third-party mirror shows ÖDA fields with taxonomy names (e.g. `oda_DelayedAnnouncementFlag`, `oda_ExplanationTextBlock`) → forms may rest on an XBRL-like taxonomy; the parser could bind to element names instead of Turkish labels. S4 verifies. |
| T4 | **Wrong (half)** | Both are alive: `pykap` 0.2.0 (2026-03-12, MIT), `kap-client` 1.2.0 (2026-07-17, MIT, httpx+pydantic). But neither returns the disclosure **body** (list + attachment download). `kap-client` uses a browser-imitating User-Agent to pass the WAF. → our own thin client (ADR-0001); list body format taken from kap-client. |
| T5 | **Wrong** | v1.0 GA 2026-04-03; latest in README v1.4.0. PG **17 and 18**. `text_config` required; `<@>` returns negative scores (lower = better); `to_bm25query(q, 'index_name')` is **mandatory** in prepared statements / PL-pgSQL / partial indexes → always this form with psycopg. No Turkish config in the README; PG's built-in `turkish` snowball config to be checked in `pg_ts_config` (Step 7). No Docker image, prebuilt binaries exist → own image: `pgvector/pgvector:pg18` + pg_textsearch binary. |

## 3. New findings that affect the roadmap

1. **Three flags, not one.** Forms carry "Güncelleme mi?" (update), "Düzeltme mi?" (correction) and "Ertelenmiş mi?"
   (deferred). The roadmap only considered *correction*. In observed samples **updates are very common** (buyback
   progress, dividend date setting, capital increase CMB filing → approval → registration). Different meanings:
   *correction* = the previous one was wrong (invalidates); *update* = new state of the same event (appended, old stays
   in history). → events schema gets `version_type ∈ {initial, update, correction}` (Step 7).
2. **Type ≠ event.** BIST announced that some companies disclose buybacks via ÖDA instead of the form; one company
   announced a dividend via ÖDA (General). "Who announced a buyback in the last 3 months" answered only from the form
   type would be incomplete. → added to the scope ADR as an open question (decided in Step 4).
3. **Derived numbers, the most likely form of H2.** An existing AI summary site's capital-increase summary contained an
   **increase percentage** not present in the source (computed from current and target capital). Not invented, but not
   verbatim. → How does the number gate treat "derived" numbers? Decided in Step 2.
4. **Number-format traps (for the Step 2 test list):** `4.930.000.000,000` (3 decimals), `238,16425`,
   `( 40.000.000 Nominal TL)` (parenthesis + space), `924.308,89-TL` (separator, not minus), **dot decimal** in fund
   free text `0.1474188170477262 TL`, `%233,33`, unitless `0,0006` in a table cell (unit in the column header "Sermayeye Oranı (%)").
5. **Share-group rows.** Dividend and capital tables have one row per share group (A/B/C, traded/not traded, ISIN).
   An "event" is a set of values per group, not a single value.

## 4. Local spike — decision rules (BEFORE measuring)

`make spike` → `docs/spike-01-measurement.json`. Depending on the output:

| Measure | Result | Decision |
|---|---|---|
| S1 robots | `/tr/Bildirim/` or the list API disallowed | NO automated download. Real sample by hand (60 golden disclosures from a browser), the rest synthetic. ADR-0001 updated. |
| S1 robots | error (5xx/connection) | Fail closed; retry next day. If it repeats, as above. |
| S2 WAF | 403/429 with honest UA | STOP. Options (your call): (a) permission e-mail to MKK/KAP, (b) 60 disclosures by hand, (c) browser UA imitation. Recommended (a)+(b); (c) not recommended. |
| S4 SSR | `ssr_orani ≥ 0.9` | Parse raw HTML. |
| S4 SSR | `< 0.9` and `next_data_json`/`next_rsc_akisi` present | Parse embedded JSON. |
| S4 SSR | neither | Evaluate the `/tr/api/BildirimPdf/{id}` dump (roadmap risk materialised). |
| S4 taxonomy | prefix on ≥ 15/20 pages | Parser binds to taxonomy element names (label text only as fallback). |
| S3 type counts | any type < 5 in 14 days | Rerun with `--days 30` (thanks to the cache only new requests hit the network). |

## 5. Local result (2026-11-24)

| Measure | Value | Prediction held? |
|---|---|---|
| `www.kap.org.tr/robots.txt` (honest UA, curl + httpx) | **HTTP 666** — non-standard code, WAF block | T1 — not measurable |
| `kap.org.tr/robots.txt` | 307 → `/en/robots.txt` (language redirect; the real site is www) | — |
| Same URL from a real browser | MKK access-block page, error no. `3225863-PPE14`, contact kapdestek@mkk.com.tr | — |
| Home page from a real browser | opens normally → path-level rule, not an IP ban | — |
| WAF (honest UA) | **refused** → §4 rule: STOP | — |
| list / SSR / taxonomy / attachments | not measured (stopped at S1) | T2, T3 open |

**Assessment.** Fail-closed behaviour worked as designed: v1.1 treated the unknown 666 code as an error and stopped
after a single robots request. Total network requests: spike ×2 + kap-diag ×2 ≈ 5.

**Decision (per the §4 table).** No browser imitation. An error report + permission request was sent to MKK with the
error number. Until a reply, `data/real/KAP_STOPPED` exists: kap_client v1.2 and `make kap-diag` never touch the
network while it does. Steps that need no real data (2 number gate, 3 synthetic generator) proceed without waiting.

**Lesson (for the README "limitations").** Kalkan's "the defence's false alarm" lesson came back from the other
direction: this time *our* client was caught by someone else's defence. Making the spike the first half-day task meant
the data path broke on day 1 rather than day 4.
