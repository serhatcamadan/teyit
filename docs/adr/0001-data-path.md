# ADR-0001 — KAP data path: our own thin client, honest identity, polite fetching

- Status: **Suspended — waiting for MKK reply** · proposed 2026-11-23, updated 2026-11-24

## Context
Two libraries offer raw access: `pykap` 0.2.0 (March 2026) and `kap-client` 1.2.0 (July 2026, MIT). Both return
disclosure lists and attachments but **not the disclosure body** (form fields, free text). Teyit's entire value is in
the body. `kap-client` gets past KAP's WAF with a User-Agent that imitates a browser.

## Decision
1. `teyit/kap_client.py`: two calls over httpx. List: `POST /tr/api/disclosure/members/byCriteria` (body format taken
   from kap-client). Detail: `GET /tr/Bildirim/{id}` HTML. The libraries are references, not dependencies.
2. **Honest identity:** `User-Agent: TeyitArastirma/0.1 (personal portfolio; ≥2 s; repo link)`. If the WAF refuses,
   the client does not silently switch to browser imitation; it raises `AccessBlocked` and a human decides.
3. **Politeness enforced in code (tested):** ≥ 2 s + jitter between requests; disk cache (the same request never
   hits the network twice); per-run request budget; robots.txt per RFC 9309 (4xx → no restriction, 5xx/error →
   fail closed); no retry on 401/403/429; requests only to KAP domains; up to 5 redirects within KAP domains.
4. Sample of ~250–300 disclosures, fetched once and reused from cache. Total network requests < 400.

## Alternatives
- Using `kap-client` directly: no body, browser imitation → rejected.
- Third-party mirrors (news sites, Borsacoo): altered format, murkier licensing → rejected.
- A data-vendor licence: disproportionate for a portfolio project; the right path if this became a product.

## Update 2026-11-24 — the open question materialised
Honest UA on `www.kap.org.tr/robots.txt` → HTTP 666 (WAF). From a real browser, the same URL shows an MKK block page
(error no. `3225863-PPE14`), while the home page opens normally → path-level rule, not an IP ban.
- (c) browser imitation **rejected**: circumventing an explicit block by hiding identity contradicts the project's
  "trustworthy AI" claim. Under RFC 9309 an unreadable robots.txt means "fully disallowed".
- (a) applied: error report + scope description + permission/channel question sent to kapdestek@mkk.com.tr.
- Until a reply, `data/real/KAP_STOPPED` exists → the client never touches the network (enforced in code, tested).

| MKK reply | Path |
|---|---|
| Permission (even conditional) | Conditions recorded here, stop file removed, spike re-run from S1. |
| Refusal or no reply (≤ 5 business days) | (b): 60 golden disclosures saved **by hand** from a browser at human pace; measurements on 60 real + synthetic. The 250–300 target is dropped and stated as a limitation in the README. |
| A recommended channel (data service/API) | Cost and terms evaluated; if disproportionate for a portfolio project → (b). |
