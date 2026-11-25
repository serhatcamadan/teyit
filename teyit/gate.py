"""TEYİT · gate.py — SAYI KAPISI                                        v1.3 · 2026-11-25
v1.3: a bare year (1900–2100, no unit) is EQUAL when a source DATE has that year ("Kasım 2026'daki" ↔ "2 Kasım 2026
      tarihli"). Found in Step 8 A08 via --explain: the only sentence was dropped for echoing the year. Post-hoc (dev set).
v1.2: unit hint "Nominal Tutarı (TL)" (KAP buyback table header) → nominal_TL. Found in Step 8 R5: the code-rendered
      "287.000 nominal TL" was rejected against that header (only "(TL)" was read as a hint).
v1.1: ATIF KAPSAMI. alintilar {kaynak_id: metin} verilirse, [kaynak:ID] taşıyan cümlenin sayıları YALNIZCA o
      kaynakta aranır. Neden: mutasyon testinde "4 milyar TL" başka bir bildirimde (sermaye) geçtiği için geri alım
      cevabında kapıdan geçti — sayı kanıtta VAR ama YANLIŞ kanıtta. Bilinmeyen ID'ye atıf → kaynakta_yok.

number_gate(cevap, alintilar) → GateResult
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

from .numbers_tr import Number, Unit, extract_numbers, fold


class Verdict(str, Enum):
    EQUAL = "esit"
    UNIT_MISMATCH = "birim_uyusmaz"
    ROUNDING = "yuvarlama"
    DERIVED = "turetilmis"
    NOT_IN_SOURCE = "kaynakta_yok"


@dataclass(frozen=True)
class NumberVerdict:
    bas: int
    son: int
    birim: Unit
    hukum: Verdict
    alinti: int | None = None      # eşleşen alıntının sırası
    atifli: bool = False           # cümlede atıf vardı ve arama o kaynak(lar)la sınırlandı


@dataclass
class GateResult:
    verdicts: list[NumberVerdict] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(h.hukum is Verdict.EQUAL for h in self.verdicts)

    @property
    def sebep_kodu(self) -> str | None:
        return None if self.passed else "sayi_dogrulanamadi"

    def counts(self) -> dict[str, int]:
        d = {h.value: 0 for h in Verdict}
        for h in self.verdicts:
            d[h.hukum.value] += 1
        return d


_MUAF = re.compile(r"\[(?:kaynak|chunk|bildirim)\s*[:#]\s*[\w.-]+\]|(?m:^\s*\d{1,2}[.)]\s)")
_IPUCU = [
    (re.compile(r"nominal\s+(tl|deger)|tl\s+nominal|nominal\s+tutar\w*\s*\(\s*tl\s*\)"), Unit.NOMINAL_TL),  # v1.2
    (re.compile(r"(?<![a-z])(tl|try|turk lirasi)(?![a-z])|₺"), Unit.TL),
    (re.compile(r"%|yuzde|oran"), Unit.PERCENT),
    (re.compile(r"(?<![a-z])adet(?![a-z])"), Unit.COUNT),
    (re.compile(r"(?<![a-z])(usd|dolar)|\$"), Unit.USD),
    (re.compile(r"(?<![a-z])(eur|euro|avro)|€"), Unit.EUR),
]
TURETME_SINIRI = 40      # alıntı başına en çok bu kadar sayı çiftlenir (O(n²))


def unit_hints(alinti: str) -> set[Unit]:
    k = fold(alinti)
    return {b for d, b in _IPUCU if d.search(k)}


def _units_compatible(c: Number, s: Number, ipucu: set[Unit]) -> bool:
    if Unit.DATE in (c.birim, s.birim):
        return c.birim is s.birim
    if c.birim is s.birim or c.birim is Unit.NONE:
        return True
    if {c.birim, s.birim} == {Unit.YEAR, Unit.NONE}:
        return True
    return s.birim is Unit.NONE and c.birim in ipucu


def _round_to(x: Decimal, q: Decimal) -> Decimal | None:
    try:
        return x.quantize(q, rounding=ROUND_HALF_UP) if q.as_tuple().exponent <= 0 else \
            (x / q).quantize(Decimal(1), rounding=ROUND_HALF_UP) * q
    except InvalidOperation:
        return None


def _is_derivable(c: Number, kaynak: list[Number]) -> bool:
    adaylar = [s.deger for s in kaynak if s.birim not in (Unit.DATE, Unit.YEAR) and s.deger != 0][:TURETME_SINIRI]
    hedef = set(c.adaylar)
    for a, b in permutations(adaylar, 2):
        for x in (a + b, a - b, a * b, a / b, a / b * 100, (a - b) / b * 100):
            if _round_to(x, c.kuantum) in hedef:
                return True
    return False


def _is_bare_year(c: Number) -> bool:
    return (c.birim in (Unit.NONE, Unit.YEAR) and len(c.adaylar) == 1 and c.kuantum == 1
            and 1900 <= c.deger <= 2100)


def number_verdict(c: Number, alintilar: list[list[Number]], ipuclari: list[set[Unit]]) -> tuple[Verdict, int | None]:
    birim_hatasi: int | None = None
    for i, kaynak in enumerate(alintilar):
        for s in kaynak:
            if set(c.adaylar) & set(s.adaylar):
                if _units_compatible(c, s, ipuclari[i]):
                    return Verdict.EQUAL, i
                birim_hatasi = i if birim_hatasi is None else birim_hatasi
    if birim_hatasi is not None:
        return Verdict.UNIT_MISMATCH, birim_hatasi
    if c.birim is Unit.DATE:
        return Verdict.NOT_IN_SOURCE, None
    if _is_bare_year(c):                                    # v1.3: "Kasım 2026" ↔ source date "2 Kasım 2026"
        for i, kaynak in enumerate(alintilar):
            if any(s.birim is Unit.DATE and s.deger // 10000 == c.deger for s in kaynak):
                return Verdict.EQUAL, i
    for i, kaynak in enumerate(alintilar):
        for s in kaynak:
            if s.birim is not Unit.DATE and _units_compatible(c, s, ipuclari[i]) and \
                    any(_round_to(a, c.kuantum) in set(c.adaylar) for a in s.adaylar):
                return Verdict.ROUNDING, i
    for i, kaynak in enumerate(alintilar):
        if _is_derivable(c, kaynak):
            return Verdict.DERIVED, i
    if _is_derivable(c, [s for k in alintilar for s in k]):
        return Verdict.DERIVED, None
    return Verdict.NOT_IN_SOURCE, None


_ATIF = re.compile(r"\[kaynak\s*[:#]\s*([\w.-]+)\]")
_CUMLE_SONU = re.compile(r"(?<=[.!?])\s+|\n")   # ";" bölmez: atıf tüm cümleyi kapsar


def _sentences(metin: str) -> list[tuple[int, int]]:
    sinirlar, bas = [], 0
    for m in _CUMLE_SONU.finditer(metin):
        sinirlar.append((bas, m.start()))
        bas = m.end()
    sinirlar.append((bas, len(metin)))
    return sinirlar


def number_gate(cevap: str, alintilar: list[str] | dict[str, str]) -> GateResult:
    idler = list(alintilar) if isinstance(alintilar, dict) else [str(i) for i in range(len(alintilar))]
    metinler = list(alintilar.values()) if isinstance(alintilar, dict) else list(alintilar)
    muaf = [(m.start(), m.end()) for m in _MUAF.finditer(fold(cevap))]
    kaynak = [extract_numbers(a) for a in metinler]
    ipucu = [unit_hints(a) for a in metinler]
    cumleler = _sentences(cevap)
    result = GateResult()
    for c in extract_numbers(cevap):
        if any(x <= c.bas and c.son <= y for x, y in muaf):
            continue
        x, y = next(((x, y) for x, y in cumleler if x <= c.bas < y), (0, len(cevap)))
        atiflar = _ATIF.findall(cevap[x:y]) if isinstance(alintilar, dict) else []
        if atiflar:
            secili = [i for i, k in enumerate(idler) if k in atiflar]
            h, j = number_verdict(c, [kaynak[i] for i in secili], [ipucu[i] for i in secili])
            j = secili[j] if j is not None else None
        else:
            h, j = number_verdict(c, kaynak, ipucu)
        result.verdicts.append(NumberVerdict(c.bas, c.son, c.birim, h, j, bool(atiflar)))
    return result
