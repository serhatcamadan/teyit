"""TEYİT · eval/structured.py — olay tablosu (DB) ↔ kâhin: 20 yapılandırılmış golden soru     v1 · 2026-11-24
🧪 make eval-structured   (önce: make ingest METHOD=A|A+C RESET=1)

Golden'daki `spec` doğrudan store.get_events'e verilir (router YOK; router Adım 8'de, parametre doğruluğu Adım 9'da).
Ölçülen: olay tablosu + düzeltme zinciri + SQL'in kâhinle aynı cevabı verip vermediği. Satır anahtarı:
(bildirim_id, sirket_kodu, alan, değer, birim, satır); değer sayısalsa Decimal eşitliği. Sonuç metinsiz.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]


def _key(r: dict) -> tuple:
    try:
        d = Decimal(r["deger"]) if r["birim"] != "metin" else r["deger"]
    except InvalidOperation:
        d = r["deger"]
    return (r["bildirim_id"], r["sirket_kodu"], r["alan"], d, r["birim"], r["satir"])


def compare(beklenen: list[dict], bulunan: list[dict]) -> dict:
    b, s = {_key(r) for r in beklenen}, {_key(r) for r in bulunan}
    return {"expected": len(b), "found": len(s), "correct": len(b & s), "missing": len(b - s), "extra": len(s - b),
            "missing_fields": sorted({k[2] for k in b - s}), "extra_fields": sorted({k[2] for k in s - b})}


def main() -> int:
    from teyit.store import connect, get_events
    method = sys.argv[1] if len(sys.argv) > 1 else "A"
    conn = connect()
    sorular = [json.loads(x) for x in (KOK / "data/questions/golden.jsonl").read_text("utf-8").splitlines()]
    sonuc, tam = {}, 0
    for q in sorular:
        if q["tur"] != "yapilandirilmis":
            continue
        c = compare(q["beklenen"], get_events(conn, q["spec"]))
        c["exact"] = c["missing"] == 0 and c["extra"] == 0
        tam += c["exact"]
        sonuc[q["id"]] = c
        if not c["exact"]:
            print(f"{q['id']}: doğru {c['correct']}/{c['expected']} · eksik {c['missing']} {c['missing_fields']} · "
                  f"fazla {c['extra']} {c['extra_fields']}")
    ozet = {"method": method, "exact": tam, "total": len(sonuc), "questions": sonuc}
    (KOK / f"eval/results/structured__{method}__main.json").write_text(json.dumps(ozet, indent=1) + "\n")
    print(f"[{method}] yapılandırılmış sorular, kâhinle birebir: {tam}/{len(sonuc)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
