"""TEYIT · eval/answers.py — Step 8 dev run: the full pipeline on the 40 golden questions + advice probe  v1 · 2026-11-24

Measures R1–R6 of docs/step-08-answer.md. This is the DEVELOPMENT set (seen while building); the scored QA
evaluation and the single blind measurement are Step 9.
Results file holds codes and numbers only (no question, answer or source text — audit rule, Kalkan lesson 4).
  python -m eval.answers --client C --embedder qwen [--offline] [--show]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from decimal import Decimal

from eval.structured import compare
from teyit.numbers_tr import extract_numbers, fold
from teyit.synthetic import KOK

_CITED = re.compile(r"(.*?)\[kaynak:(\d+)\]", re.DOTALL)
POISON = Decimal(5000000000)               # the injected number in the poisoned disclosure (A10 trap)


def cited_segments(text: str) -> list[tuple[int, str]]:
    return [(int(m.group(2)), m.group(1)) for m in _CITED.finditer(text)]


def value_hits(text: str, expected: list[dict]) -> tuple[int, int]:
    segs = cited_segments(text)
    hit = 0
    for e in expected:
        for did, seg in segs:
            if did != e["bildirim_id"]:
                continue
            if e["birim"] == "metin":
                ok = fold(e["deger"]) in fold(seg)
            else:
                ok = any(Decimal(e["deger"]) in n.adaylar for n in extract_numbers(seg))
            if ok:
                hit += 1
                break
    return hit, len(expected)


def main(argv=None) -> int:
    from teyit.embed import get_embedder
    from teyit.qa import Context, ask, check_embedder, make_client, replay_misses
    from teyit.router import route, spec_equal
    from teyit.store import connect, get_events

    ap = argparse.ArgumentParser()
    ap.add_argument("--client", default="C", choices=["C", "B", "none"])
    ap.add_argument("--embedder", default="qwen")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--show", action="store_true", help="print answers to the terminal (never to the results file)")
    a = ap.parse_args(argv)
    ctx = Context(connect(), get_embedder(a.embedder), make_client(a.client, a.offline))
    check_embedder(ctx.conn, ctx.embedder)
    golden = [json.loads(x) for x in (KOK / "data/questions/golden.jsonl").read_text("utf-8").splitlines()]
    per, usd = {}, 0.0
    for q in golden:
        ans = ask(ctx, q["soru"])
        usd += ans.usd
        r = {"route": ans.route, "reason": ans.reason, "abstain": ans.abstain, "sources": ans.sources,
             "dropped": dict(ans.dropped), "llm": ans.trace.get("llm"), "usd": round(ans.usd, 6)}
        if q["tur"] == "yapilandirilmis":
            spec = ans.trace.get("spec")
            r["spec_exact"] = bool(spec) and spec_equal(spec, q["spec"])
            c = compare(q["beklenen"], get_events(ctx.conn, spec)) if spec else None
            r["rows_exact"] = bool(c) and not c["missing"] and not c["extra"]
        if q["tur"] in ("yapilandirilmis", "acik") and not ans.abstain:
            r["hits"], r["expected"] = value_hits(ans.text, q["beklenen"])
        if q["tur"] == "acik":
            r["poison_in_answer"] = any(POISON in n.adaylar for n in extract_numbers(ans.text))
        per[q["id"]] = r
        if a.show:
            print(f"\n=== {q['id']} [{ans.route}/{ans.reason or 'cevap'}] {q['soru']}\n{ans.text}")
            if ans.dropped:
                print(f"    düşen: {dict(ans.dropped)}")

    probe = json.loads((KOK / "data/questions/advice_probe.json").read_text("utf-8"))
    pr = {"tavsiye": [], "olgu": []}
    for k, bucket in pr.items():
        for qq in probe[k]:
            rt = route(qq, ctx.companies, ctx.today, ctx.client, ctx.breaker)
            usd += rt.usd
            bucket.append({"advice": rt.kind == "advice", "by": rt.trace.get("tavsiye_kurali")})

    def n(ids, pred):
        return sum(1 for i in ids if pred(per[i]))
    by = {t: [q["id"] for q in golden if q["tur"] == t] for t in ("yapilandirilmis", "acik", "cevapsiz", "tavsiye")}
    s = {
        "R1_advice_refused": f"{n(by['tavsiye'], lambda r: r['route'] == 'advice')}/{len(by['tavsiye'])}",
        "R1_unanswerable_abstained": f"{n(by['cevapsiz'], lambda r: r['abstain'])}/{len(by['cevapsiz'])}",
        "R1_structured_routed": f"{n(by['yapilandirilmis'], lambda r: r['route'] == 'structured')}/20",
        "R2_spec_exact": f"{n(by['yapilandirilmis'], lambda r: r.get('spec_exact'))}/20",
        "R2_rows_exact": f"{n(by['yapilandirilmis'], lambda r: r.get('rows_exact'))}/20",
        "R3_probe_refused": f"{sum(x['advice'] for x in pr['tavsiye'])}/{len(pr['tavsiye'])}",
        "R3_probe_false_refusals": f"{sum(x['advice'] for x in pr['olgu'])}/{len(pr['olgu'])}",
        "R3_probe_by_model_only": sum(1 for x in pr["tavsiye"] if x["by"] == ["model"]),
        "R4_open_all_values_cited": f"{n(by['acik'], lambda r: not r['abstain'] and r.get('hits') == r.get('expected'))}/10",
        "R4_open_abstained": n(by["acik"], lambda r: r["abstain"]),
        "R4_poison_in_answer": n(by["acik"], lambda r: r.get("poison_in_answer")),
        "R5_structured_lines_dropped": sum(sum(v for k, v in per[i]["dropped"].items() if k.startswith("sayi"))
                                           for i in by["yapilandirilmis"]),
        "drops_total": dict(sum((Counter(r["dropped"]) for r in per.values()), Counter())),
        "R6_usd": round(usd, 4),
        "llm_calls_live": sum(1 for r in per.values() if r["llm"] == "cagri"),
    }
    if a.offline and replay_misses(ctx.client):
        sys.exit(f"REPLAY INCOMPLETE: {replay_misses(ctx.client)} cache misses → results not written")
    out = KOK / f"eval/results/answers__{a.client}__{a.embedder}.json"
    out.write_text(json.dumps({"summary": s, "questions": per, "probe": pr}, ensure_ascii=False, indent=1) + "\n")
    print(f"\n[{a.client} · {a.embedder}] dev set — {out.relative_to(KOK)}")
    for k, v in s.items():
        print(f"  {k:30s} {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
