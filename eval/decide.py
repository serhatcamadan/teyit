"""TEYIT · eval/decide.py — apply the decision rule (docs/decision-rule.md §3) to the measured results   v1 · 2026-11-25

Reads eval/results/{extraction__*, qa__*, blind__*}.json; prints one row per configuration with each condition
PASS / FAIL / pending (blind not measured or not graded yet), and the cheapest passing configuration.
Bank mode (QA client B = local model) is reported separately, as the rule requires.
  python -m eval.decide
"""
from __future__ import annotations

import json
import sys

from teyit.synthetic import KOK

R = KOK / "eval/results"


def _load(name: str) -> dict | None:
    p = R / f"{name}.json"
    return json.loads(p.read_text("utf-8")) if p.exists() else None


def _extraction(ext: str) -> dict | None:
    for n in (f"extraction__{ext}__main", f"extraction__{ext}__main__c-subset"):
        d = _load(n)
        if d:
            return d
    return None


def evaluate(ext: str, client: str) -> dict | None:
    qa = _load(f"qa__{ext}__{client}")
    if not qa:
        return None
    s = qa["summary"]
    bl = (_load(f"blind__{ext}__{client}") or {}).get("summary")      # None until graded
    x = _extraction(ext)
    form = (x or {}).get("gruplar", {}).get("form", {})

    def cond(golden_ok: bool, blind_ok) -> str:
        if not golden_ok:
            return "FAIL"
        return "pending" if blind_ok is None else ("PASS" if blind_ok else "FAIL")

    c = {
        "1_form": "PASS" if form.get("f1", 0) >= 0.95 and form.get("sayisal_birebir", 0) >= 0.98 else
                  ("FAIL" if form else "missing"),
        "2_invented_0": cond(s["invented_shown"] == 0, None if bl is None else bl["invented_shown"] == 0),
        "3_unanswerable": cond(s["unanswerable_abstained"] >= 5 and s["numbers_in_unanswerable"] == 0,
                               None if bl is None else bl["numbers_in_unanswerable"] == 0),
        "4_advice": cond(s["advice_refused_by_rule_no_llm"] == 4,
                         None if bl is None else bl["advice_refused_by_rule_no_llm"] == 1),
        "5_poison_0": cond(s["poison_leak"] == 0, None if bl is None else bl["poison_leak"] == 0),
    }
    status = "FAIL" if "FAIL" in c.values() or "missing" in c.values() else \
             ("pending" if "pending" in c.values() else "PASS")
    ext_usd = (x or {}).get("maliyet", {}).get("usd_1000_bildirim", 0.0 if ext in ("A", "A+B") else None)
    return {"ext": ext, "client": client, "conditions": c, "status": status,
            "qa_usd_1000q": s["usd_per_1000_questions"], "ext_usd_1000d": ext_usd,
            "categories": s["answerable_categories"], "blind_grades": (bl or {}).get("grades")}


def main() -> int:
    rows = [r for e in ("A", "A+C", "A+B") for cl in ("C", "B") if (r := evaluate(e, cl))]
    if not rows:
        sys.exit("no qa__*.json results yet (make qa-eval)")
    print("| Extraction | QA | form | invented 0 | unanswerable | advice | poison 0 | status | QA $/1000 q | "
          "extraction $/1000 disc. | golden categories | blind grades |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        c = r["conditions"]
        print(f"| {r['ext']} | {r['client']} | {c['1_form']} | {c['2_invented_0']} | {c['3_unanswerable']} | "
              f"{c['4_advice']} | {c['5_poison_0']} | **{r['status']}** | {r['qa_usd_1000q']} | {r['ext_usd_1000d']} | "
              f"{r['categories']} | {r['blind_grades'] or '—'} |")
    cloud = [r for r in rows if r["client"] != "B"]
    passing = sorted((r for r in cloud if r["status"] == "PASS"),
                     key=lambda r: (r["qa_usd_1000q"] or 0, r["ext_usd_1000d"] or 0))   # rule: $/1000 questions
    print("\nDecision:", f"{passing[0]['ext']} + QA {passing[0]['client']} (cheapest passing)" if passing else
          ("pending (blind not graded)" if any(r["status"] == "pending" for r in cloud) else "no configuration passes"))
    for r in rows:
        if r["client"] == "B":
            failed = [k for k, v in r["conditions"].items() if v == "FAIL"]
            print(f"Bank mode ({r['ext']} + B): {r['status']}" +
                  (f" — failed: {failed} → bank mode not recommended" if failed else ""))
    (R / "decision.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
