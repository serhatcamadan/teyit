# ADR-0002 — Scope, KVKK and the "real text never enters the repo" rule

- Status: **Accepted** · 2026-11-23 (open question closed in Step 4, 2026-11-24)

## Scope (v1)
| Type (KAP subject name) | Path |
|---|---|
| Payların Geri Alınmasına İlişkin Bildirim (share buyback) | form → deterministic parser [A] |
| Kar Payı Dağıtım İşlemlerine İlişkin Bildirim (dividend) | form → [A] |
| Sermaye Artırımı - Azaltımı İşlemlerine İlişkin Bildirim (capital increase/decrease) | form → [A] |
| Özel Durum Açıklaması (Genel) (material event, ÖDA) — contracts / tenders / new business only | free text → LLM [B]/[C] + quote gate + number gate |

## Out of scope
- **Share trading disclosures by individuals:** personal data. KVKK (Turkish data-protection law) data minimisation:
  personal data not needed for the purpose is not processed. Legal-entity names are not personal data; board-member
  names may appear in ÖDA text but are **not** extracted as fields.
- PDF attachments, financial statements, price data (v2).
- Investment advice: refused by rule, never sent to an LLM (in Turkey, investment advisory is a licensed activity).

## Data handling rule
1. Real KAP text (HTML, cache, labelling files) lives only under `data/real/`, **gitignored**.
2. Committed: disclosure ID lists (`data/real/ids/`), aggregate metrics, textless result files.
3. The live demo and CI run only on the synthetic "Kurgusal Borsa" corpus.
4. Audit logs and result files are textless. This is **enforced in code**: `teyit/audit.py` rejects any value that is
   not code-shaped with `TextLeak` (lesson from the Kalkan incident note of 2026-11-22).

## Rationale
No published terms of use were found on kap.org.tr. The CMB (SPK) page on MKK states that disclosures are distributed
simultaneously by contracted data vendors, i.e. redistribution is a licensed activity. Teyit does not redistribute KAP
content; it processes it locally for personal research only. Limitation: Teyit verifies **fidelity to the source**,
not truth (disclosures are not content-audited by MKK; responsibility lies with the KAP member).

## Open question → decided in Step 4
Some companies announce buybacks/dividends via ÖDA instead of the form. **Decision:** ÖDA-announced dividends are
included in structured answers, flagged `kaynak=serbest_metin` (free text); they must pass LLM extraction + the
number gate. Missing them would make "who announced a dividend" answers wrong.
