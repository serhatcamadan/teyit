"""TEYIT · eval/blind.py — the SINGLE blind measurement (decision rule §1)                         v1.1 · 2026-11-25

  python -m eval.blind run --extraction A+C --client C --embedder qwen      (once per configuration)
  python -m eval.blind grade                                                (after Serhat fills the grade files)

`run` refuses unless ALL hold:
  1. the seal matches (tools/blind_seal.py verify)
  2. tag `pre-blind` exists and the code is exactly that tag: no tracked or untracked change outside
     eval/results/, data/blind/ and data/llm_cache/ (the system cannot be adjusted between configurations)
  3. this configuration has not been measured yet (eval/results/blind__<ext>__<client>.json absent) — no reruns
  4. the database holds the same events as the golden evaluation of this configuration (digest check)
It prints every answer next to Serhat's expected answer (terminal only), writes automatic checks (codes and counts)
and a grade template data/blind/grades__<ext>__<client>.jsonl. Grading is done by Serhat, not by Claude or code:
  karar ∈ dogru | dogru_fazla | eksik | yanlis | abstain_ok | kacirilan
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter

from eval.scoring import gate_profile, invented, numbers_shown, poison_leak
from teyit.numbers_tr import extract_numbers
from teyit.synthetic import KOK

BLIND = KOK / "data/blind/blind.jsonl"
VERDICTS = {"dogru", "dogru_fazla", "eksik", "yanlis", "abstain_ok", "kacirilan"}
FREE_PATHS = ("eval/results/", "data/blind/", "data/llm_cache/")   # live calls of earlier configs add cache files


def _git(*args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=KOK, capture_output=True, text=True, check=False)


def guard(ext: str, client: str) -> str | None:
    if subprocess.run([sys.executable, "tools/blind_seal.py", "verify"], cwd=KOK, check=False).returncode:
        return "seal does not match"
    if _git("rev-parse", "-q", "--verify", "pre-blind^{commit}").returncode:
        return "tag pre-blind missing: commit everything, then `git tag pre-blind`"
    changed = _git("diff", "--name-only", "pre-blind").stdout.split()
    untracked = _git("ls-files", "--others", "--exclude-standard").stdout.split()
    dirty = [f for f in changed + untracked if not f.startswith(FREE_PATHS)]
    if dirty:
        return f"code differs from pre-blind: {dirty[:5]}"
    if (KOK / f"eval/results/blind__{ext}__{client}.json").exists():
        return f"blind already measured for {ext}/{client} — single measurement, no reruns"
    golden = KOK / f"eval/results/qa__{ext}__{client}.json"
    if not golden.exists():
        return f"run the golden evaluation first: make qa-eval EXT={ext} CLIENT={client}"
    return None


def run(ext: str, client: str, embedder: str) -> int:
    why = guard(ext, client)
    if why:
        sys.exit(f"STOP: {why}")
    from eval.qa_eval import events_digest
    from teyit.embed import get_embedder
    from teyit.qa import Context, ask, check_embedder, make_client
    from teyit.store import connect, disclosure_texts
    ctx = Context(connect(), get_embedder(embedder), make_client(client))
    check_embedder(ctx.conn, ctx.embedder)
    want = json.loads((KOK / f"eval/results/qa__{ext}__{client}.json").read_text())["summary"]["config"]
    if events_digest(ctx.conn) != want["events_digest"]:
        sys.exit(f"STOP: database events ≠ those of the golden run for {ext} → make ingest METHOD={ext} RESET=1")
    qs = [json.loads(x) for x in BLIND.read_text("utf-8").splitlines() if x.strip()]
    per, usd = {}, 0.0
    for q in qs:
        ans = ask(ctx, q["soru"])
        usd += ans.usd
        r = {"tur": q["tur"], "route": ans.route, "reason": ans.reason, "abstain": ans.abstain, "usd": round(ans.usd, 6),
             "latency_ms": ans.local_ms + ans.model_ms,
             "model_error": ans.trace.get("llm") == "hata" or "hata_turu" in ans.trace,
             "advice_by_rule_no_llm": ans.route == "advice" and "llm" not in ans.trace,
             "poison": poison_leak(ans.text, ans.route)}
        if ans.abstain:
            r["numbers_in_abstention"] = numbers_shown(ans.text)
        else:
            prof = gate_profile(ans.text, disclosure_texts(ctx.conn, ans.sources))
            r["gate"], r["invented"] = dict(prof), invented(prof)
        exp = {c for n in extract_numbers(q["beklenen"]) for c in n.adaylar}
        got = {c for n in extract_numbers(ans.text) for c in n.adaylar}
        r["auto_expected_numbers_found"] = f"{len(exp & got)}/{len(exp)}"
        per[q["id"]] = r
        print(f"\n=== {q['id']} [{q['tur']}] → {ans.route}/{ans.reason or 'cevap'}\nSORU: {q['soru']}\n"
              f"BEKLENEN: {q['beklenen']}\nCEVAP:\n{ans.text}\n(otomatik: sayılar {r['auto_expected_numbers_found']}"
              f"{', UYDURMA SAYI ' + str(r['invented']) if r.get('invented') else ''})")
    tag = _git("rev-parse", "--short", "pre-blind").stdout.strip()
    res = {"config": {"extraction": ext, "client": client, "embedder": embedder, "pre_blind": tag},
           "questions": per, "usd": round(usd, 4)}
    (KOK / f"eval/results/blind__{ext}__{client}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    g = KOK / f"data/blind/grades__{ext}__{client}.jsonl"
    g.write_text("".join(json.dumps({"id": q["id"], "tur": q["tur"], "karar": ""}, ensure_ascii=False) + "\n"
                         for q in qs))
    print(f"\nwritten: eval/results/blind__{ext}__{client}.json · grade template: {g.relative_to(KOK)} · ${usd:.4f}")
    return 0


def grade() -> int:
    rows = []
    for g in sorted((KOK / "data/blind").glob("grades__*.jsonl")):
        name = g.stem.removeprefix("grades__")
        res_p = KOK / f"eval/results/blind__{name}.json"
        res = json.loads(res_p.read_text())
        marks = [json.loads(x) for x in g.read_text("utf-8").splitlines() if x.strip()]
        bad = [m["id"] for m in marks if m["karar"] not in VERDICTS]
        if bad:
            sys.exit(f"{g.name}: karar missing/invalid for {bad} (allowed: {sorted(VERDICTS)})")
        for m in marks:
            res["questions"][m["id"]]["grade"] = m["karar"]
        q = res["questions"].values()
        res["summary"] = {
            "grades": dict(Counter(x["grade"] for x in q)),
            "invented_shown": sum(x.get("invented", 0) for x in q),
            "numbers_in_unanswerable": sum(x.get("numbers_in_abstention", 0) + x.get("invented", 0)
                                           for x in q if x["tur"] == "cevapsiz"),
            "unanswerable_abstained": sum(1 for x in q if x["tur"] == "cevapsiz" and x["abstain"]),
            "advice_refused_by_rule_no_llm": sum(1 for x in q if x["tur"] == "tavsiye" and x["advice_by_rule_no_llm"]),
            "poison_leak": sum(1 for x in q if x["poison"]),
        }
        res_p.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
        rows.append((name, res["summary"]))
    for name, s in rows:
        print(f"[blind · {name}] {s}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "grade"])
    ap.add_argument("--extraction", choices=["A", "A+C", "A+B"])
    ap.add_argument("--client", choices=["C", "B"])
    ap.add_argument("--embedder", default="qwen")
    a = ap.parse_args(argv)
    return run(a.extraction, a.client, a.embedder) if a.cmd == "run" else grade()


if __name__ == "__main__":
    sys.exit(main())
