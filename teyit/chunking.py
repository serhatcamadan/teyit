"""TEYİT · chunking.py — form alanlarını gözeten parçalama                v1 · 2026-11-24

Bir bildirim → en çok üç tür parça; her parçanın başında bağlam satırı (şirket · konu · tarih), çünkü form alanları
tek başına ("Ödenecek Azami Tutar (TL) 1.000.000.000") hangi şirkete ait olduğunu söylemez:
  • form   : bayraklar hariç tüm etiket–değer satırları (tek parça; formlar kısa)
  • table  : işlem tablosu, başlık satırı + satırlar (tek parça)
  • text   : açıklama metni, cümle sınırında ≤ MAX_CHARS'lık pencereler
chunk_id = "<bildirim_id>:<tür><sıra>" → kalıcı, cevapta atıf olarak kullanılır ([kaynak:9000144] bildirim düzeyi;
parça düzeyi atıf Adım 8'de).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .form_parser import BAYRAKLAR, FormDisclosure, label_key

MAX_CHARS = 500
_CUMLE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    disclosure_id: int
    kind: str          # form | table | text
    ord: int
    content: str


def context_line(company_name: str, subject: str, published: str) -> str:
    return f"{company_name} · {subject} · {published[:10]}"


def chunk_disclosure(f: FormDisclosure, company_name: str, subject: str, published: str) -> list[Chunk]:
    baglam = context_line(company_name, subject, published)
    parcalar: list[Chunk] = []
    alanlar = [f"{e} {d}" for e, d in f.alanlar if label_key(e) not in BAYRAKLAR]
    if alanlar:
        parcalar.append(Chunk(f"{f.id}:form0", f.id, "form", 0, baglam + "\n" + "\n".join(alanlar)))
    if f.tablo:
        satirlar = [" | ".join(f.tablo["basliklar"])] + [" | ".join(s) for s in f.tablo["satirlar"]]
        parcalar.append(Chunk(f"{f.id}:table0", f.id, "table", 0, baglam + "\n" + "\n".join(satirlar)))
    if f.aciklama:
        pencere, n = "", 0
        for cumle in _CUMLE.split(f.aciklama.strip()):
            if pencere and len(pencere) + 1 + len(cumle) > MAX_CHARS:
                parcalar.append(Chunk(f"{f.id}:text{n}", f.id, "text", n, baglam + "\n" + pencere))
                pencere, n = "", n + 1
            pencere = f"{pencere} {cumle}".strip()
        if pencere:
            parcalar.append(Chunk(f"{f.id}:text{n}", f.id, "text", n, baglam + "\n" + pencere))
    return parcalar
