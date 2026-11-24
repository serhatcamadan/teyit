"""TEYİT · tools/diag_llm.py — tek çağrılık model teşhisi (önbelleksiz)      v1 · 2026-11-24
🧪 make diag-B   ·   make diag-C (~$0.002)

Ölçümden ÖNCE: modelin bu prompt + şemayla makul sürede, düşünmeden, geçerli JSON döndürdüğünü doğrular.
Çıktı yalnızca sayılar ve kodlardır (bildirim sentetik; yine de metin basılmaz).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from teyit.backends.openai_compat import ChatClient, config_B, config_C
from teyit.extract import SEMA, _source_text, apply_gates, build_messages
from teyit.form_parser import read_synthetic_html


def main() -> int:
    hangi = (sys.argv[1] if len(sys.argv) > 1 else "B").upper()
    ayar = config_B() if hangi == "B" else config_C()
    if hangi == "C" and not ayar.anahtar:
        sys.exit("OPENAI_API_KEY yok")
    b = json.loads((KOK / "data/synthetic/hard/corpus.jsonl").read_text("utf-8").splitlines()[0])
    f = read_synthetic_html(b["html"])
    kaynak = _source_text(f)
    istemci = ChatClient(ayar)
    govde = istemci._body(build_messages(kaynak), SEMA)
    print(f"{hangi} · {ayar.model} · {ayar.taban_url} · zaman aşımı {ayar.zaman_asimi_sn:.0f} sn · "
          f"reasoning_effort={govde.get('reasoning_effort')} · max={govde.get('max_tokens') or govde.get('max_completion_tokens')}")
    t0 = time.monotonic()
    try:
        r = istemci.http.post(f"{ayar.taban_url.rstrip('/')}/chat/completions", json=govde,
                              headers={"Authorization": f"Bearer {ayar.anahtar}"})
    except httpx.TimeoutException:
        print(f"✗ ZAMAN AŞIMI ({time.monotonic() - t0:.0f} sn). Model hâlâ düşünüyor olabilir: `ollama ps`, "
              f"Ollama sürümü (`ollama -v`), ya da TEYIT_LLM_TIMEOUT=300 ile tekrar.")
        return 1
    except httpx.HTTPError as e:
        print(f"✗ AĞ HATASI: {type(e).__name__} — Ollama çalışıyor mu? (ollama serve)")
        return 1
    sure = time.monotonic() - t0
    if r.status_code != 200:
        print(f"✗ HTTP {r.status_code}")
        return 1
    j = r.json()
    secim, k = j["choices"][0], j.get("usage") or {}
    m = secim.get("message") or {}
    icerik = m.get("content") or ""
    dusunce = m.get("reasoning") or m.get("reasoning_content") or ""
    print(f"süre {sure:.1f} sn · finish_reason {secim.get('finish_reason')} · girdi {k.get('prompt_tokens')} · "
          f"çıktı {k.get('completion_tokens')} token · içerik {len(icerik)} kr · düşünce {len(dusunce)} kr")
    sema = govde["response_format"]["json_schema"]["schema"]["properties"]["olgular"]
    bosluk = sum(c.isspace() for c in icerik) / max(1, len(icerik))
    olgu_sayisi = icerik.count('"alinti"')                       # 3.11: f-string içinde \ ve aynı tırnak yasak
    print(f"şema sınırı maxItems={sema.get('maxItems', '—')} · üretilen olgu ≈ {olgu_sayisi} · "
          f"boşluk oranı {bosluk:.0%} · son 120 kr: {icerik[-120:]!r}")
    try:
        ham = json.loads(icerik)
    except json.JSONDecodeError:
        print("✗ İçerik geçerli JSON değil" + (" (çıktı sınırında kesildi)" if secim.get("finish_reason") == "length" else ""))
        return 1
    _, ist = apply_gates(f.id, kaynak, ham, hangi)
    print(f"olay türü {ham.get('olay_turu')} · olgu {ist.get('olgu', 0)} · kapıdan geçen {ist.get('gecen', 0)} · "
          f"düşen { {x: v for x, v in ist.items() if x not in ('olgu', 'gecen')} }")
    sorun = []
    if dusunce:
        sorun.append("model hâlâ düşünüyor (reasoning alanı dolu)")
    if sure > 60:
        sorun.append(f"yavaş ({sure:.0f} sn > 60 sn; 101 çağrı ≈ {sure * 101 / 60:.0f} dk)")
    print("✓ HAZIR — ölçüme geçebilirsin" if not sorun else "⚠ " + " · ".join(sorun))
    return 0 if not sorun else 2


if __name__ == "__main__":
    raise SystemExit(main())
