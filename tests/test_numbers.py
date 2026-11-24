"""TEYİT · test_numbers.py — Türkçe sayı/birim/tarih tuzak listesi        v1 · 2026-11-24
Örneklerin çoğu Adım 1 web incelemesinde KAP biçimlerinde gözlendi (değerler kurgusal/yuvarlak tutuldu)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from teyit.numbers_tr import Unit, extract_numbers, fold

B = Unit


def single(metin: str):
    s = extract_numbers(metin)
    assert len(s) == 1, [(metin[x.bas:x.son], x.birim) for x in s]
    return s[0]


@pytest.mark.parametrize("metin, deger, birim", [
    # --- yol haritasındaki çekirdek liste
    ("1.250.000,50 TL", "1250000.50", B.TL),
    ("1,2 milyar TL", "1200000000", B.TL),
    ("%0,7972", "0.7972", B.PERCENT),
    ("25.000.000 (Nominal TL)", "25000000", B.NOMINAL_TL),
    ("100.000 adet", "100000", B.COUNT),
    ("0,0136764 TL", "0.0136764", B.TL),
    # --- Adım 1'de gözlenen biçimler
    ("4.930.000.000,000 TL", "4930000000", B.TL),                  # 3 ondalık hane
    ("238,16425", "238.16425", B.NONE),
    ("Geri Alıma Konu Pay Miktarı ( 40.000.000 Nominal TL)", "40000000", B.NOMINAL_TL),   # parantez + boşluk
    ("924.308,89-TL", "924308.89", B.TL),                         # '-' eksi değil
    ("birim pay değeri 0.1474188170477262 TL", "0.1474188170477262", B.TL),   # noktalı ondalık
    ("%233,33 artış", "233.33", B.PERCENT),
    ("Ödenecek Azami Tutar (TL) 1.000.000.000", "1000000000", B.TL),          # birim ÖNCE, etikette
    ("Sermayeye Oranı (%) 0,0006", "0.0006", B.PERCENT),
    ("Nakit Kar Payı- Brüt (TL) :0,5995203", "0.5995203", B.TL),
    # --- birim/ölçek varyantları
    ("yüzde 10", "10", B.PERCENT),
    ("12,5%", "12.5", B.PERCENT),
    ("3,4 milyon ABD Doları", "3400000", B.USD),
    ("2 MİLYAR TL", "2000000000", B.TL),                           # büyük harf İ
    ("750 bin adet", "750000", B.COUNT),
    ("15 mn EUR", "15000000", B.EUR),
    ("₺1.500", "1500", B.TL),
    ("1,250,000.50 USD", "1250000.50", B.USD),                     # İngilizce biçim
    ("2026 yılı", "2026", B.YEAR),
])
def test_trap_list(metin, deger, birim):
    s = single(metin)
    assert s.deger == D(deger) and s.birim is birim


def test_tl_nominal_value_share_is_nominal():
    s = extract_numbers("1 TL nominal değerli paya 0,5 TL brüt kar payı")
    assert [(x.deger, x.birim) for x in s] == [(D(1), B.NOMINAL_TL), (D("0.5"), B.TL)]


def test_ambiguous_single_group_carries_two_candidates():
    s = single("1.250 TL")
    assert s.belirsiz and s.adaylar == (D(1250), D("1.25"))
    v = single("1,250 TL")
    assert v.belirsiz and v.adaylar == (D("1.25"), D(1250))     # Türkçe yorum önce


@pytest.mark.parametrize("metin, yyyymmdd", [
    ("14.07.2026", 20260714), ("1/9/2026", 20260901), ("2026-11-24", 20261124), ("14 Temmuz 2026", 20260714),
    ("3 Ağustos 2026'da", 20260803), ("31 ARALIK 2026", 20261231),
])
def test_dates_are_not_read_as_numbers(metin, yyyymmdd):
    s = single(metin)
    assert s.birim is B.DATE and s.deger == yyyymmdd


def test_invalid_date_is_not_a_date():
    assert all(x.birim is not B.DATE for x in extract_numbers("31.02.2026"))


def test_time_and_isin_are_not_numbers():
    assert extract_numbers("18:15:36") == []
    assert extract_numbers("B Grubu, TREEKIM00016") == []


def test_year_range():
    s = extract_numbers("2026-2027 takvim yılları")
    assert [(x.deger, x.birim) for x in s] == [(D(2026), B.YEAR), (D(2027), B.YEAR)]


def test_precision_is_scaled():
    assert single("1,2 milyar TL").kuantum == D("1E+8")
    assert single("0,60 TL").kuantum == D("0.01")


def test_span_refers_to_original_text():
    m = "Toplam 1.000.000 TL tutarında"
    s = single(m)
    assert m[s.bas:s.son] == "1.000.000"


def test_fold_preserves_length():
    m = "İSTANBUL ÇİFTÇİ Iğdır ŞUBAT"
    assert len(fold(m)) == len(m) and fold(m) == "istanbul ciftci igdir subat"


def test_sentence_with_many_numbers():
    s = extract_numbers("14.07.2026 tarihli kararla 40.000.000 Nominal TL paya kadar, azami 1.000.000.000 TL "
                       "tutarında geri alım; işlem fiyatı 5,10 TL, sermayeye oranı %0,0006.")
    assert [(x.deger, x.birim) for x in s] == [
        (20260714, B.DATE), (D(40000000), B.NOMINAL_TL), (D(1000000000), B.TL), (D("5.10"), B.TL),
        (D("0.0006"), B.PERCENT)]
