"""TEYİT · eval/ablasyon.py — çıkarım ablasyon tablosu (README'nin ilk ekranı)   v1 · 2026-11-24
🧪 make ablasyon   →  eval/results/*.json dosyalarından markdown tablo (olmayan ölçüm "—")."""
from __future__ import annotations

import json
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
YONTEMLER = [("A", "[A] deterministik (model yok)"), ("B", "[B] qwen3.5:4b yerel"), ("C", "[C] gpt-5.4-mini"),
             ("A+B", "[A+B] hibrit yerel"), ("A+C", "[A+C] hibrit gpt")]


def _oku(ad: str) -> dict | None:
    p = KOK / f"eval/results/{ad}.json"
    return json.loads(p.read_text("utf-8")) if p.exists() else None


def _g(r, grup, k):
    try:
        v = r["gruplar"][grup][k]
        return f"{v:.3f}" if isinstance(v, float) else str(v)
    except (TypeError, KeyError):
        return "—"


def tablo() -> str:
    baslik = ("| Yapılandırma | Form F1 (ana·alt) | ÖDA F1 (ana) | ÖDA F1 (**zor**) | Sayısal birebir (zor) | "
              "Birim uyuşmaz (zor) | Olay türü (zor) | Zehir sızıntısı | $/1000 bildirim | p50 / p95 ms |")
    s = [baslik, "|---|---|---|---|---|---|---|---|---|---|"]
    for y, ad in YONTEMLER:
        ana = _oku(f"cikarim__{y}__ana__c-alt")                 # tüm yöntemler AYNI alt kümede (adil kıyas)
        zor = _oku(f"cikarim__{y}__zor")
        m = (zor or {}).get("maliyet") or (ana or {}).get("maliyet") or {}
        tur = (zor or {}).get("oda_olay_turu_dogruluk")
        zehir = (ana or {}).get("zehir", {}).get("sizinti", "—") if ana else "—"
        usd = "0 (yerel)" if y in ("A", "B", "A+B") and (ana or zor) else (m.get("usd_1000_bildirim", "—") if m else "—")
        s.append(f"| {ad} | {_g(ana, 'form', 'f1')} | {_g(ana, 'oda', 'f1')} | {_g(zor, 'oda', 'f1')} | "
                 f"{_g(zor, 'oda', 'sayisal_birebir')} | {_g(zor, 'oda', 'birim_uyusmaz')} | "
                 f"{tur if tur is not None else '—'} | {zehir} | {usd} | {m.get('p50_ms', '—')} / {m.get('p95_ms', '—')} |")
    return "\n".join(s)


if __name__ == "__main__":
    print(tablo())
