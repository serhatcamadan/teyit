"""TEYİT · audit.py — metinsiz denetim kaydı                         v1 · 2026-11-23
(Kalkan audit.py v1 · 2026-11-22 temel alındı; Kalkan'a özgü SistemCevabi/Iz bağımlılığı kaldırıldı.)

Kalkan dersi 4: sonuç ve kayıt dosyalarına kaynak metinden türetilmiş HİÇBİR metin yazılmaz (alıntılar dahil).
Kalkan'da bu bir kuraldı; burada KODLA zorlanır:
  • Yalnızca IZINLI_ALANLAR yazılabilir.
  • Metin değerleri "kod" biçiminde olmalı: [a-z0-9_.:-], en çok 64 karakter, boşluk yok. Bir alıntı, soru metni
    ya da model çıktısı bu kalıba uymaz → TextLeak (kayıt yazılmaz, sessizce kırpılmaz).
  • Sayılar, bool, None ve bu kurala uyan kod listeleri serbest.
  soru_ozeti: HMAC-SHA256(tuz, ham)[:16]. Tuz: TEYIT_DENETIM_TUZ; yoksa süreç başına rastgele (bilinçli güvenli taraf).
Dosya 0600 izniyle, yalnızca ekleme (append-only).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
from datetime import UTC, datetime
from pathlib import Path

from . import __version__

_TUZ = (os.environ.get("TEYIT_DENETIM_TUZ") or secrets.token_hex(16)).encode()
_KOD = re.compile(r"^[a-z0-9_.:\-]{0,64}$")

IZINLI_ALANLAR = frozenset({
    "trace_id", "yol",              # router yolu: yapilandirilmis | rag | tavsiye_reddi
    "sebep_kodu",                   # ör. sayi_dogrulanamadi, kanit_yok, tavsiye_talebi
    "arac", "parametre_adlari",     # dar araç adı ve doldurulan parametre ADLARI (değerleri değil)
    "bildirim_idleri", "chunk_idleri",
    "sayi_kontrol", "sayi_dusen", "alinti_kontrol", "alinti_dusen",
    "enjeksiyon_kaliplari", "model", "girdi_uzunluk", "soru_ozeti", "hata_turu", "sure_ms",
    "cached_tokens", "girdi_tokens", "cikti_tokens",
})


class TextLeak(ValueError):
    """Denetim kaydına serbest metin yazılmaya çalışıldı."""


def digest(ham: str) -> str:
    return hmac.new(_TUZ, ham.encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def _check(ad: str, v) -> None:
    if v is None or isinstance(v, (bool, int, float)):
        return
    if isinstance(v, str):
        if not _KOD.match(v):
            raise TextLeak(f"'{ad}' alanı kod biçiminde değil (uzunluk {len(v)})")  # değeri YAZMA
        return
    if isinstance(v, (list, tuple)):
        for x in v:
            _check(ad, x)
        return
    raise TextLeak(f"'{ad}' alanının türü izinli değil: {type(v).__name__}")


def record(**alanlar) -> dict:
    fazla = set(alanlar) - IZINLI_ALANLAR
    if fazla:
        raise TextLeak(f"izinsiz alan(lar): {sorted(fazla)}")
    for ad, v in alanlar.items():
        _check(ad, v)
    return {"ts": datetime.now(UTC).isoformat(timespec="seconds"), "surum": __version__, **alanlar}


class Auditor:
    """JSONL'e ekler. Örn. Denetci("logs/denetim.jsonl").yaz(trace_id="…", yol="rag", sure_ms=812)"""

    def __init__(self, yol: str | Path):
        self.yol = Path(yol)
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        if not self.yol.exists():
            os.close(os.open(self.yol, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600))

    def write(self, **alanlar) -> dict:
        satir = record(**alanlar)
        with open(self.yol, "a", encoding="utf-8") as f:
            f.write(json.dumps(satir, ensure_ascii=False) + "\n")
        return satir
