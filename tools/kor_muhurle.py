"""TEYİT · tools/kor_muhurle.py — kör seti mühürle / doğrula              v1 · 2026-11-24
🧪 make kor-muhurle   (Adım 4: sen yazdıktan sonra BİR kez)    ·    make kor-dogrula   (Adım 9: ölçümden hemen önce)

Kör set (data/kor/kor.jsonl) Adım 9'a kadar repoya GİRMEZ (.gitignore). Repoya yalnızca SHA-256 özeti girer
(docs/kor-muhur.json). Adım 9'da: (1) sistem kodu `git tag kor-oncesi` ile dondurulur, (2) dosyanın özeti mühürle
karşılaştırılır, (3) tek ölçüm yapılır, (4) dosya repoya eklenir. Soru metni mühür dosyasına YAZILMAZ.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
KOR, MUHUR = KOK / "data/kor/kor.jsonl", KOK / "docs/kor-muhur.json"
BEKLENEN = {"yapilandirilmis": 6, "acik": 3, "cevapsiz": 2, "tavsiye": 1}


def oku() -> tuple[bytes, list[dict]]:
    ham = KOR.read_bytes()
    satirlar = [json.loads(s) for s in ham.decode("utf-8").splitlines() if s.strip()]
    for s in satirlar:
        eksik = {"id", "tur", "soru", "beklenen"} - set(s)
        if eksik:
            sys.exit(f"{s.get('id', '?')}: eksik alan {sorted(eksik)}")
    dagilim = dict(Counter(s["tur"] for s in satirlar))
    if dagilim != BEKLENEN:
        sys.exit(f"dağılım {dagilim} ≠ {BEKLENEN}")
    return ham, satirlar


def main() -> int:
    komut = sys.argv[1] if len(sys.argv) > 1 else "muhurle"
    ham, satirlar = oku()
    ozet = hashlib.sha256(ham).hexdigest()
    if komut == "muhurle":
        if MUHUR.exists():
            sys.exit("mühür zaten var; kör set bir kez mühürlenir (değiştirdiysen bu bir karar: elle sil ve gerekçeyi yaz)")
        MUHUR.write_text(json.dumps({"sha256": ozet, "adet": len(satirlar), "dagilim": BEKLENEN,
                                     "muhur_tarihi": datetime.now(UTC).date().isoformat()}, indent=1) + "\n")
        print(f"mühürlendi: {ozet[:16]}… ({len(satirlar)} soru) → {MUHUR.name}")
    else:
        m = json.loads(MUHUR.read_text())
        if m["sha256"] != ozet:
            sys.exit("KÖR SET MÜHÜRLE UYUŞMUYOR — ölçüm yapılmaz")
        print(f"mühür doğrulandı: {ozet[:16]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
