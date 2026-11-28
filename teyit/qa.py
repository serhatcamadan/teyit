"""TEYIT · qa.py — one question → one evidence-carrying answer (router → narrow tool → gates)       v1.2 · 2026-11-25
v1.2: offline cache misses are counted; answers carry local_ms + model_ms (live time, also on replay).

Narrow tools (the only things the pipeline can do with the database):
  olaylari_getir(spec)   SQL over the current_events view (corrections already applied)       → structured route
  bildirim_ara(soru)     hybrid BM25 + vector + RRF over chunks, top disclosures               → open route
Every answer is audited WITHOUT text (audit.py enforces it): route, reason codes, ids, gate counts, cost.
Circuit breaker: after `max_failures` consecutive model errors the model is skipped for `cooldown_s`; the pipeline
then degrades (advice rules still refuse; open questions get a source list without numbers).
CLI:  python -m teyit.qa "soru" [--client C|B|none] [--embedder hash|qwen]
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import date

from . import answer as A
from .router import route
from .synthetic import KOK

TOP_CHUNKS = 10
MAX_DISCLOSURES = 6
SYNTHETIC_TODAY = date(2026, 11, 20)        # reference day of the synthetic corpus and golden questions


class CircuitBreaker:
    def __init__(self, max_failures: int = 3, cooldown_s: float = 60.0, clock=time.monotonic):
        self.max, self.cooldown, self.clock = max_failures, cooldown_s, clock
        self.failures, self.opened_at = 0, None

    def allow(self) -> bool:
        if self.opened_at is None:
            return True
        if self.clock() - self.opened_at >= self.cooldown:       # half-open: one trial call
            self.opened_at, self.failures = None, self.max - 1
            return True
        return False

    def success(self) -> None:
        self.failures, self.opened_at = 0, None

    def failure(self) -> None:
        self.failures += 1
        if self.failures >= self.max:
            self.opened_at = self.clock()


@dataclass
class Context:
    conn: object
    embedder: object
    client: object | None = None
    today: date = SYNTHETIC_TODAY
    breaker: CircuitBreaker = field(default_factory=CircuitBreaker)
    auditor: object | None = None
    _companies: list | None = None

    @property
    def companies(self):
        if self._companies is None:
            from .store import companies
            self._companies = companies(self.conn)
        return self._companies


def search_disclosures(ctx: Context, question: str, company: str | None = None) -> list[int]:
    from .store import search_hybrid
    hits = search_hybrid(ctx.conn, question, ctx.embedder.embed_query(question), k=TOP_CHUNKS)
    ids: list[int] = []
    for cid, _ in hits:
        d = int(cid.split(":")[0])
        if d not in ids:
            ids.append(d)
    if company:                                                   # focus, never widen: keep the named company's
        from .store import disclosure_meta  # disclosures first
        meta = disclosure_meta(ctx.conn, ids)
        ids = [d for d in ids if meta[d]["company_code"] == company] or ids
    return ids[:MAX_DISCLOSURES]


def _with_related(ctx: Context, ids: list[int]) -> list[int]:
    """Add the correction of any retrieved invalidated disclosure (and vice versa) — corrections travel together."""
    from .store import disclosure_meta
    meta = disclosure_meta(ctx.conn, ids)
    extra = [m["invalidated_by"] for m in meta.values() if m["invalidated_by"]] + \
            [m["invalidates"] for m in meta.values() if m["invalidates"]]
    return ids + [x for x in dict.fromkeys(extra) if x not in ids]


def open_evidence(ctx: Context, question: str, company: str | None = None) -> list[A.Evidence]:
    from .store import disclosure_meta, disclosure_texts
    ids = _with_related(ctx, search_disclosures(ctx, question, company))
    return A.build_evidence(ids, disclosure_meta(ctx.conn, ids), disclosure_texts(ctx.conn, ids))


def check_embedder(conn, embedder) -> None:
    """Query vectors from another model are silently meaningless → refuse to start instead."""
    stored = {r[0] for r in conn.execute("SELECT DISTINCT embedder FROM chunks").fetchall()}
    if stored and stored != {embedder.name}:
        raise SystemExit(f"chunks were embedded with {sorted(stored)}, queries with {embedder.name} → "
                         "use the same EMBEDDER as make ingest")


MAX_QUESTION_CHARS = 500


def ask(ctx: Context, question: str) -> A.Answer:
    from .normalize import canonical
    from .store import disclosure_meta, disclosure_texts, get_events
    t0 = time.monotonic()
    question = " ".join(canonical(question).split())     # NFKC, invisible/control characters removed (Step 10)
    if len(question) > MAX_QUESTION_CHARS:
        return A.abstain("input", "girdi_cok_uzun", {"girdi_uzunluk": len(question)})
    r = route(question, ctx.companies, ctx.today, ctx.client, ctx.breaker)
    if r.kind == "advice":
        ans = A.Answer("advice", A.ADVICE_TEXT, True, r.reason)
    elif r.kind in ("out_of_scope", "abstain"):
        ans = A.abstain(r.kind, r.reason)
    elif r.kind == "structured":
        rows = get_events(ctx.conn, r.spec)
        ids = sorted({x["bildirim_id"] for x in rows})
        ans = A.render_structured(rows, disclosure_meta(ctx.conn, ids), disclosure_texts(ctx.conn, ids), r.spec)
    else:
        ans = A.answer_open(question, open_evidence(ctx, question, r.company), ctx.client, ctx.breaker)
    ans.usd += r.usd
    ans.model_ms += r.model_ms
    ans.local_ms = int((time.monotonic() - t0) * 1000)
    ans.trace = {**r.trace, **ans.trace, "spec": r.spec}
    if ctx.auditor is not None:
        from .audit import digest
        ctx.auditor.write(trace_id=uuid.uuid4().hex[:16], yol=ans.route, sebep_kodu=ans.reason,
                          arac={"structured": "olaylari_getir", "open": "bildirim_ara"}.get(ans.route),
                          parametre_adlari=sorted(r.spec) if r.spec else None, bildirim_idleri=ans.sources,
                          sayi_dusen=sum(v for k, v in ans.dropped.items() if k.startswith("sayi")),
                          alinti_dusen=ans.dropped.get("alinti_yok", 0), soru_ozeti=digest(question),
                          girdi_uzunluk=len(question), sure_ms=int((time.monotonic() - t0) * 1000))
    return ans


def make_client(name: str, offline: bool = False, cache_write: bool = True):
    from .backends.openai_compat import ChatClient, config_B, config_C
    if name == "none":
        return None
    cache = KOK / "data/llm_cache" / f"qa_{name}"
    cfg = {"B": config_B, "C": config_C}[name](cache)
    cfg.onbellek_yaz = cache_write
    if offline:                    # replay only: a cache miss becomes a ModelError, never a request — and is COUNTED
        import httpx
        misses: list[str] = []

        def refuse(req):
            misses.append(req.url.path)
            raise httpx.ConnectError("offline: cache miss")
        cfg.anahtar = cfg.anahtar or "offline"
        c = ChatClient(cfg, httpx.Client(transport=httpx.MockTransport(refuse)))
        c.offline_misses = misses  # evals refuse to report a replay with misses (Step 9: C01 degraded silently)
        return c
    return ChatClient(cfg)


def replay_misses(client) -> int:
    return len(getattr(client, "offline_misses", []))


def main(argv=None) -> int:
    from .embed import get_embedder
    from .store import connect
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--client", default="C", choices=["C", "B", "none"])
    ap.add_argument("--embedder", default=os.environ.get("TEYIT_EMBEDDER", "qwen"))
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--explain", action="store_true", help="print dropped sentences and why (terminal only)")
    a = ap.parse_args(argv)
    ctx = Context(connect(), get_embedder(a.embedder), make_client(a.client, a.offline))
    check_embedder(ctx.conn, ctx.embedder)
    ans = ask(ctx, a.question)
    print(ans.text)
    if a.explain:
        print(f"\n[route trace] {ans.trace}", file=sys.stderr)
        for code, did, text, detail in ans.debug:
            print(f"[düştü:{code}] [kaynak:{did}] {text!r}\n    ayrıntı: {detail!r}", file=sys.stderr)
    print(f"\n[{ans.route} · {ans.reason or 'cevap'} · düşen {dict(ans.dropped)} · ${ans.usd:.4f}]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
