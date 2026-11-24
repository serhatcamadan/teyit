"""TEYİT · tools/korpus_goster.py — sentetik bildirimleri okunur biçimde göster   v1 · 2026-11-24
🧪 make goster S=ZEYRQ        (şirket kodu)   ·   make goster S=9000079   (bildirim no)   ·   make goster   (şirket listesi)
Kör seti yazarken korpusu okumak serbesttir; sistemin ÇIKTILARINA bakmak yasaktır (henüz yok zaten)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
korpus = [json.loads(s) for s in (KOK / "data/sentetik/korpus.jsonl").read_text("utf-8").splitlines()]
arg = sys.argv[1] if len(sys.argv) > 1 else ""
if not arg:
    for kod, ad in sorted({(b["sirket_kodu"], b["sirket_adi"]) for b in korpus}):
        print(f"{kod}  {ad}  ({sum(b['sirket_kodu'] == kod for b in korpus)} bildirim)")
for b in korpus:
    if arg and arg in (b["sirket_kodu"], str(b["id"])):
        print(f"\n━━ {b['id']} · {b['yayin'][:16].replace('T', ' ')} · {b['konu']}\n{b['metin']}")
