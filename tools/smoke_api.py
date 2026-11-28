"""TEYIT · tools/smoke_api.py — the five UI example questions against a running API              v1.1 · 2026-11-27
Same questions as the example buttons (golden S01, A01, A10, C05, T01). For each: route, reason, cited ids vs the
oracle's ids, latency. Exit 1 if any answer differs from the golden expectation (route / abstain / sources).
  python tools/smoke_api.py http://127.0.0.1:8001        (local stack)   ·   https://<domain>   (VPS, Step 11b)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx

KOK = Path(__file__).resolve().parents[1]
IDS = ["S01", "A01", "A10", "C05", "T01"]
WANT = {"yapilandirilmis": ("structured", False), "acik": ("open", False), "cevapsiz": (None, True),
        "tavsiye": ("advice", True)}


def main(url: str) -> int:
    golden = {q["id"]: q for q in map(json.loads, (KOK / "data/questions/golden.jsonl").read_text("utf-8").splitlines())}
    bad = 0
    with httpx.Client(base_url=url.rstrip("/"), timeout=60) as c:
        print("sağlık:", c.get("/saglik").json())
        for i in IDS:
            q = golden[i]
            r = c.post("/sor", json={"soru": q["soru"]})
            if r.status_code != 200:
                print(f"{i}: HTTP {r.status_code} {r.text[:120]}")
                bad += 1
                continue
            d = r.json()
            got = sorted(k["id"] for k in d["kaynaklar"])
            rows = q.get("beklenen")                       # unanswerable/advice: a plain-text explanation, not rows
            exp = sorted({b["bildirim_id"] for b in rows}) if isinstance(rows, list) else []
            route, abstain = WANT[q["tur"]]
            ok = (route is None or d["yol"] == route) and d["cevapsiz"] == abstain and set(exp) <= set(got)
            bad += not ok
            print(f"{i} {'OK ' if ok else 'FARK'} yol={d['yol']:<12} sebep={d['sebep'] or '-':<14} "
                  f"kaynak {len(got)} (beklenen {len(exp)} ⊆: {set(exp) <= set(got)}) · {d['sure_ms']} ms")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8001"))
