"""TEYİT · numbers_tr.py — Türkçe sayı / birim / ölçek / tarih normalleştirici   v1 · 2026-11-24

extract_numbers(metin) → [Sayi]: her sayı için (aday değerler, birim, ölçek, yazılış hassasiyeti, metindeki konum).

Kurallar (her biri tests/test_numbers.py'de tuzak örneğiyle):
  • Ayraç: hem '.' hem ',' varsa sondaki ondalıktır ("1.250.000,50", "1,250,000.50").
    Yalnızca '.': ilk grup 1–3 hane ve sonraki tüm gruplar tam 3 hane → binlik ("40.000.000"); değilse ondalık ("0.1474…").
    Yalnızca ',': tek virgül → ondalık ("238,16425"); 3 haneli çok grup → İngilizce binlik ("1,250,000").
    TEK grup + tam 3 hane ("1.250" / "1,250") BELİRSİZ → iki aday (Türkçe yorum önce). Kapı adaylardan birinin eşleşmesini kabul eder.
  • Ölçek kelimesi: bin, milyon/mn, milyar/mlr, trilyon → değere uygulanır; hassasiyet (kuantum) da ölçeklenir.
  • Birim, önce sayının SONRASINDAN aranır, yoksa ÖNCESİNDEN ("Azami Tutar (TL) 1.000.000.000", "%0,7972", "Oranı (%) 0,0006").
      TL ≠ nominal_TL ≠ adet. "TL nominal değerli" ve "Nominal TL" → nominal_TL.
  • '-' asla eksi işareti değildir: "924.308,89-TL" ayraçtır, "2026-2027" aralıktır. (KAP'ta negatif tutar v1'de kapsam dışı.)
  • Tarih ve saatler önce bulunur, sayı olarak okunmaz: dd.mm.yyyy, d/m/yyyy, yyyy-mm-dd, "14 Temmuz 2026"; hh:mm(:ss).
    Tarih → birim TARIH, değer yyyymmdd. 1900–2100 arası çıplak tam sayı + "yıl" bağlamı ya da "2026-2027" → YIL.
  • Harfe yapışık rakamlar sayı değildir (ISIN "TREEKIM00016", "B2B").
Değerler Decimal; float yok.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum


class Unit(str, Enum):
    TL = "TL"
    NOMINAL_TL = "nominal_TL"
    COUNT = "adet"
    PERCENT = "yuzde"
    USD = "USD"
    EUR = "EUR"
    DATE = "tarih"
    YEAR = "yil"
    NONE = "yok"


@dataclass(frozen=True)
class Number:
    adaylar: tuple[Decimal, ...]   # ölçek uygulanmış değer(ler); belirsizse >1
    birim: Unit
    kuantum: Decimal               # yazılış hassasiyeti × ölçek ("1,2 milyar" → 1E+8)
    bas: int                       # metindeki konum (ölçek/birim dahil değil)
    son: int
    belirsiz: bool = False

    @property
    def deger(self) -> Decimal:
        return self.adaylar[0]


# ---- uzunluk koruyan katlama: Türkçe harf → ASCII küçük, NBSP → boşluk ------------------------------------------
_KATLA = str.maketrans({"İ": "i", "I": "i", "ı": "i", "Ş": "s", "ş": "s", "Ğ": "g", "ğ": "g", "Ü": "u", "ü": "u",
                        "Ö": "o", "ö": "o", "Ç": "c", "ç": "c", " ": " ", " ": " ", " ": " "})


def fold(s: str) -> str:
    k = s.translate(_KATLA)
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in k)


AYLAR = {a: i for i, a in enumerate(
    ["ocak", "subat", "mart", "nisan", "mayis", "haziran", "temmuz", "agustos", "eylul", "ekim", "kasim", "aralik"], start=1)}
_TARIH_DESENLERI = [
    (re.compile(r"(?<![\d.])(\d{1,2})[./](\d{1,2})[./](\d{4})(?![\d])"), "gay"),
    (re.compile(r"(?<![\d-])(\d{4})-(\d{2})-(\d{2})(?![\d])"), "yag"),
    (re.compile(r"(?<!\d)(\d{1,2})\s+(" + "|".join(AYLAR) + r")\w*\s+(\d{4})(?!\d)"), "g_ad_y"),
]
_SAAT = re.compile(r"(?<![\d:])\d{1,2}:\d{2}(?::\d{2})?(?![\d:])")
_YIL_ARALIK = re.compile(r"(?<![\w.,])((?:19|20)\d{2})\s*-\s*((?:19|20)\d{2})(?![\w.,])")

_SAYI = re.compile(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?)(?![\w])")

_OLCEK = {"bin": 3, "milyon": 6, "mn": 6, "mio": 6, "milyar": 9, "mlr": 9, "trilyon": 12}
_SONRA_OLCEK = re.compile(r"\s*(trilyon|milyar|milyon|mlr|mio|mn|bin)\b")
_SONRA_BIRIM = [
    (re.compile(r"\s*[()]?\s*-?\s*nominal\s+(tl|try|deger)"), Unit.NOMINAL_TL),
    (re.compile(r"\s*\(?\s*-?\s*(tl|try|₺|turk lirasi)\b\s*,?\s*(nominal)?"), None),   # None → TL ya da nominal
    (re.compile(r"\s*-?\s*₺"), Unit.TL),
    (re.compile(r"\s*\(?\s*-?\s*(adet|pay)\b"), Unit.COUNT),
    (re.compile(r"\s*-?\s*(usd|abd dolari|dolar)\b|\s*\$"), Unit.USD),
    (re.compile(r"\s*-?\s*(eur|euro|avro)\b|\s*€"), Unit.EUR),
    (re.compile(r"\s*%"), Unit.PERCENT),
]
_ONCE_BIRIM = [
    (re.compile(r"(%|yuzde)\s*$|\(\s*%\s*\)\s*:?\s*$"), Unit.PERCENT),
    (re.compile(r"nominal\s+(tl|deger)\w*\s*\)?\s*:?\s*$"), Unit.NOMINAL_TL),
    (re.compile(r"(\(\s*(tl|try)\s*\)|₺)\s*:?\s*$"), Unit.TL),
    (re.compile(r"(\(\s*(usd|abd dolari)\s*\)|\$)\s*:?\s*$"), Unit.USD),
    (re.compile(r"(\(\s*(eur|avro)\s*\)|€)\s*:?\s*$"), Unit.EUR),
    (re.compile(r"\(\s*adet\s*\)\s*:?\s*$"), Unit.COUNT),
]
_YIL_BAGLAM = re.compile(r"\s*(takvim\s+)?yil|\s*(mali|hesap)\s+yil")


def _parse_decimal(ham: str) -> tuple[list[Decimal], int, bool]:
    """Ham sayı dizgisi → (aday değerler, ondalık hane, belirsiz mi)."""
    nokta, virgul = "." in ham, "," in ham
    if nokta and virgul:
        ond = "," if ham.rfind(",") > ham.rfind(".") else "."
        bin_ = "." if ond == "," else ","
        tam, kesir = ham.replace(bin_, "").split(ond)
        return [Decimal(f"{tam}.{kesir}")], len(kesir), False
    if not (nokta or virgul):
        return [Decimal(ham)], 0, False
    ayrac = "." if nokta else ","
    gruplar = ham.split(ayrac)
    binlik_bicimi = 1 <= len(gruplar[0]) <= 3 and all(len(g) == 3 for g in gruplar[1:])
    if len(gruplar) > 2:                                   # "40.000.000" / "1,250,000"
        return [Decimal("".join(gruplar))], 0, False
    tek_kesir = Decimal(f"{gruplar[0]}.{gruplar[1]}")
    if binlik_bicimi:                                      # "1.250" / "1,250": belirsiz
        binlik = Decimal("".join(gruplar))
        turkce_once = [binlik, tek_kesir] if ayrac == "." else [tek_kesir, binlik]
        return turkce_once, (0 if ayrac == "." else 3), True
    return [tek_kesir], len(gruplar[1]), False             # "0.1474…", "238,16425", "1,2"


def _overlaps(spanlar: list[tuple[int, int]], b: int, s: int) -> bool:
    return any(b < y and x < s for x, y in spanlar)


def extract_numbers(metin: str) -> list[Number]:
    k = fold(metin)
    assert len(k) == len(metin)
    result: list[Number] = []
    dolu: list[tuple[int, int]] = []

    for desen, tur in _TARIH_DESENLERI:
        for m in desen.finditer(k):
            if _overlaps(dolu, m.start(), m.end()):
                continue
            a, b, c = m.groups()
            try:
                if tur == "gay":
                    t = date(int(c), int(b), int(a))
                elif tur == "yag":
                    t = date(int(a), int(b), int(c))
                else:
                    t = date(int(c), AYLAR[b], int(a))
            except ValueError:
                continue
            dolu.append((m.start(), m.end()))
            result.append(Number((Decimal(t.strftime("%Y%m%d")),), Unit.DATE, Decimal(1), m.start(), m.end()))
    dolu += [(m.start(), m.end()) for m in _SAAT.finditer(k)]

    for m in _YIL_ARALIK.finditer(k):
        if _overlaps(dolu, m.start(), m.end()):
            continue
        dolu.append((m.start(), m.end()))
        for g in (1, 2):
            result.append(Number((Decimal(m.group(g)),), Unit.YEAR, Decimal(1), m.start(g), m.end(g)))

    for m in _SAYI.finditer(k):
        if _overlaps(dolu, m.start(), m.end()):
            continue
        adaylar, ondalik, belirsiz = _parse_decimal(m.group(1))
        kuyruk, bas_metin = k[m.end(): m.end() + 40], k[max(0, m.start() - 40): m.start()]
        us = 0
        if mo := _SONRA_OLCEK.match(kuyruk):
            us = _OLCEK[mo.group(1)]
            kuyruk = kuyruk[mo.end():]
        birim = Unit.NONE
        for desen, b in _SONRA_BIRIM:
            if mb := desen.match(kuyruk):
                birim = b or (Unit.NOMINAL_TL if mb.group(2) else Unit.TL)
                break
        if birim is Unit.NONE:
            for desen, b in _ONCE_BIRIM:
                if desen.search(bas_metin):
                    birim = b
                    break
        olcek = Decimal(10) ** us
        if (birim is Unit.NONE and us == 0 and ondalik == 0 and not belirsiz and 1900 <= adaylar[0] <= 2100
                and _YIL_BAGLAM.match(kuyruk)):
            birim = Unit.YEAR
        result.append(Number(tuple(a * olcek for a in adaylar), birim, (Decimal(1).scaleb(-ondalik)) * olcek,
                          m.start(), m.end(), belirsiz))
    return sorted(result, key=lambda s: s.bas)
