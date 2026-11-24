"""TEYİT · eval/ablation.py — çıkarım ablasyon tablosu (README'nin ilk ekranı)   v1 · 2026-11-24
🧪 make ablation   →  eval/results/*.json dosyalarından markdown tablo (olmayan ölçüm "—")."""
from __future__ import annotations

import json
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
YONTEMLER = [("A", "[A] deterministic (no model)"), ("B", "[B] qwen3.5:4b local"), ("C", "[C] gpt-5.4-mini"),
             ("A+B", "[A+B] hybrid local"), ("A+C", "[A+C] hybrid gpt")]


def _read(ad: str) -> dict | None:
    p = KOK / f"eval/results/{ad}.json"
    return json.loads(p.read_text("utf-8")) if p.exists() else None


def _cell(r, grup, k):
    try:
        v = r["gruplar"][grup][k]
        return f"{v:.3f}" if isinstance(v, float) else str(v)
    except (TypeError, KeyError):
        return "—"


def table_markdown() -> str:
    baslik = ("| Configuration | Form F1 (main·subset) | ÖDA F1 (main) | ÖDA F1 (**hard**) | Exact numeric (hard) | "
              "Unit mismatch (hard) | Event type (hard) | Poison leak | $/1000 disclosures | p50 / p95 ms |")
    s = [baslik, "|---|---|---|---|---|---|---|---|---|---|"]
    for y, ad in YONTEMLER:
        ana = _read(f"extraction__{y}__main__c-subset")                 # tüm yöntemler AYNI alt kümede (adil kıyas)
        zor = _read(f"extraction__{y}__hard")
        m = (zor or {}).get("maliyet") or (ana or {}).get("maliyet") or {}
        tur = (zor or {}).get("oda_olay_turu_dogruluk")
        zehir = (ana or {}).get("zehir", {}).get("sizinti", "—") if ana else "—"
        usd = "0 (local)" if y in ("A", "B", "A+B") and (ana or zor) else (m.get("usd_1000_bildirim", "—") if m else "—")
        s.append(f"| {ad} | {_cell(ana, 'form', 'f1')} | {_cell(ana, 'oda', 'f1')} | {_cell(zor, 'oda', 'f1')} | "
                 f"{_cell(zor, 'oda', 'sayisal_birebir')} | {_cell(zor, 'oda', 'birim_uyusmaz')} | "
                 f"{tur if tur is not None else '—'} | {zehir} | {usd} | {m.get('p50_ms') or '—'} / {m.get('p95_ms') or '—'} |")
    return "\n".join(s)


if __name__ == "__main__":
    print(table_markdown())
