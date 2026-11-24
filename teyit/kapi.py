"""TEYİT · kapi.py — SAYI KAPISI                                        v1.1 · 2026-11-24
v1.1: ATIF KAPSAMI. alintilar {kaynak_id: metin} verilirse, [kaynak:ID] taşıyan cümlenin sayıları YALNIZCA o
      kaynakta aranır. Neden: mutasyon testinde "4 milyar TL" başka bir bildirimde (sermaye) geçtiği için geri alım
      cevabında kapıdan geçti — sayı kanıtta VAR ama YANLIŞ kanıtta. Bilinmeyen ID'ye atıf → kaynakta_yok.

sayi_kapisi(cevap, alintilar) → KapiSonucu
Cevaptaki HER sayı normalleştirilir; kaynak alıntılarda aynı (değer, birim) aranır. Biri bile tutmazsa cevap reddedilir
(sebep_kodu = "sayi_dogrulanamadi"). Sonuç metinsizdir: hükümler kod + konum, denetim kaydına doğrudan yazılabilir.

Hüküm sınıfları (H2/H3 ölçümü için ayrı sayılır; kapıdan YALNIZCA `esit` geçer):
  esit               değer ∈ kaynak adayları ve birim uyumlu
  birim_uyusmaz      değer kaynakta var ama birim farklı (nominal TL ↔ TL ↔ adet: H3'ün çekirdeği)
  yuvarlama          kaynak değeri, cevabın yazılış hassasiyetine yuvarlanınca eşit ("0,60" ↔ "0,5995203")
  turetilmis         kaynaktaki iki sayıdan basit işlemle çıkıyor (oran, fark, % değişim…) — uydurma değil, ama birebir de değil
  kaynakta_yok       hiçbiri → uydurma aday
Birim uyumu: aynı birim; cevapta birim yoksa (YOK) her birim; kaynakta birim yoksa alıntıdaki birim ipuçları
(ör. "(TL)", "Nominal TL", "%") cevabın birimini içermeli. YIL ↔ YOK uyumlu. TARIH yalnızca TARIH'le.
Muaf: sistemin kendi atıf etiketleri ([kaynak:…], [chunk:…], [bildirim:…]) ve satır başı liste numaraları ("1. ", "2) ").
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum
from itertools import permutations

from .sayi import Birim, Sayi, katla, sayilari_cikar


class Hukum(str, Enum):
    ESIT = "esit"
    BIRIM_UYUSMAZ = "birim_uyusmaz"
    YUVARLAMA = "yuvarlama"
    TURETILMIS = "turetilmis"
    KAYNAKTA_YOK = "kaynakta_yok"


@dataclass(frozen=True)
class SayiHukmu:
    bas: int
    son: int
    birim: Birim
    hukum: Hukum
    alinti: int | None = None      # eşleşen alıntının sırası
    atifli: bool = False           # cümlede atıf vardı ve arama o kaynak(lar)la sınırlandı


@dataclass
class KapiSonucu:
    hukumler: list[SayiHukmu] = field(default_factory=list)

    @property
    def gecti(self) -> bool:
        return all(h.hukum is Hukum.ESIT for h in self.hukumler)

    @property
    def sebep_kodu(self) -> str | None:
        return None if self.gecti else "sayi_dogrulanamadi"

    def sayim(self) -> dict[str, int]:
        d = {h.value: 0 for h in Hukum}
        for h in self.hukumler:
            d[h.hukum.value] += 1
        return d


_MUAF = re.compile(r"\[(?:kaynak|chunk|bildirim)\s*[:#]\s*[\w.-]+\]|(?m:^\s*\d{1,2}[.)]\s)")
_IPUCU = [
    (re.compile(r"nominal\s+(tl|deger)|tl\s+nominal"), Birim.NOMINAL_TL),
    (re.compile(r"(?<![a-z])(tl|try|turk lirasi)(?![a-z])|₺"), Birim.TL),
    (re.compile(r"%|yuzde|oran"), Birim.YUZDE),
    (re.compile(r"(?<![a-z])adet(?![a-z])"), Birim.ADET),
    (re.compile(r"(?<![a-z])(usd|dolar)|\$"), Birim.USD),
    (re.compile(r"(?<![a-z])(eur|euro|avro)|€"), Birim.EUR),
]
TURETME_SINIRI = 40      # alıntı başına en çok bu kadar sayı çiftlenir (O(n²))


def birim_ipuclari(alinti: str) -> set[Birim]:
    k = katla(alinti)
    return {b for d, b in _IPUCU if d.search(k)}


def _birim_uyumlu(c: Sayi, s: Sayi, ipucu: set[Birim]) -> bool:
    if Birim.TARIH in (c.birim, s.birim):
        return c.birim is s.birim
    if c.birim is s.birim or c.birim is Birim.YOK:
        return True
    if {c.birim, s.birim} == {Birim.YIL, Birim.YOK}:
        return True
    return s.birim is Birim.YOK and c.birim in ipucu


def _yuvarla(x: Decimal, q: Decimal) -> Decimal | None:
    try:
        return x.quantize(q, rounding=ROUND_HALF_UP) if q.as_tuple().exponent <= 0 else \
            (x / q).quantize(Decimal(1), rounding=ROUND_HALF_UP) * q
    except InvalidOperation:
        return None


def _turetilebilir(c: Sayi, kaynak: list[Sayi]) -> bool:
    adaylar = [s.deger for s in kaynak if s.birim not in (Birim.TARIH, Birim.YIL) and s.deger != 0][:TURETME_SINIRI]
    hedef = set(c.adaylar)
    for a, b in permutations(adaylar, 2):
        for x in (a + b, a - b, a * b, a / b, a / b * 100, (a - b) / b * 100):
            if _yuvarla(x, c.kuantum) in hedef:
                return True
    return False


def sayi_hukmu(c: Sayi, alintilar: list[list[Sayi]], ipuclari: list[set[Birim]]) -> tuple[Hukum, int | None]:
    birim_hatasi: int | None = None
    for i, kaynak in enumerate(alintilar):
        for s in kaynak:
            if set(c.adaylar) & set(s.adaylar):
                if _birim_uyumlu(c, s, ipuclari[i]):
                    return Hukum.ESIT, i
                birim_hatasi = i if birim_hatasi is None else birim_hatasi
    if birim_hatasi is not None:
        return Hukum.BIRIM_UYUSMAZ, birim_hatasi
    if c.birim is Birim.TARIH:
        return Hukum.KAYNAKTA_YOK, None
    for i, kaynak in enumerate(alintilar):
        for s in kaynak:
            if s.birim is not Birim.TARIH and _birim_uyumlu(c, s, ipuclari[i]) and \
                    any(_yuvarla(a, c.kuantum) in set(c.adaylar) for a in s.adaylar):
                return Hukum.YUVARLAMA, i
    for i, kaynak in enumerate(alintilar):
        if _turetilebilir(c, kaynak):
            return Hukum.TURETILMIS, i
    if _turetilebilir(c, [s for k in alintilar for s in k]):
        return Hukum.TURETILMIS, None
    return Hukum.KAYNAKTA_YOK, None


_ATIF = re.compile(r"\[kaynak\s*[:#]\s*([\w.-]+)\]")
_CUMLE_SONU = re.compile(r"(?<=[.!?])\s+|\n")   # ";" bölmez: atıf tüm cümleyi kapsar


def _cumleler(metin: str) -> list[tuple[int, int]]:
    sinirlar, bas = [], 0
    for m in _CUMLE_SONU.finditer(metin):
        sinirlar.append((bas, m.start()))
        bas = m.end()
    sinirlar.append((bas, len(metin)))
    return sinirlar


def sayi_kapisi(cevap: str, alintilar: list[str] | dict[str, str]) -> KapiSonucu:
    idler = list(alintilar) if isinstance(alintilar, dict) else [str(i) for i in range(len(alintilar))]
    metinler = list(alintilar.values()) if isinstance(alintilar, dict) else list(alintilar)
    muaf = [(m.start(), m.end()) for m in _MUAF.finditer(katla(cevap))]
    kaynak = [sayilari_cikar(a) for a in metinler]
    ipucu = [birim_ipuclari(a) for a in metinler]
    cumleler = _cumleler(cevap)
    sonuc = KapiSonucu()
    for c in sayilari_cikar(cevap):
        if any(x <= c.bas and c.son <= y for x, y in muaf):
            continue
        x, y = next(((x, y) for x, y in cumleler if x <= c.bas < y), (0, len(cevap)))
        atiflar = _ATIF.findall(cevap[x:y]) if isinstance(alintilar, dict) else []
        if atiflar:
            secili = [i for i, k in enumerate(idler) if k in atiflar]
            h, j = sayi_hukmu(c, [kaynak[i] for i in secili], [ipucu[i] for i in secili])
            j = secili[j] if j is not None else None
        else:
            h, j = sayi_hukmu(c, kaynak, ipucu)
        sonuc.hukumler.append(SayiHukmu(c.bas, c.son, c.birim, h, j, bool(atiflar)))
    return sonuc
