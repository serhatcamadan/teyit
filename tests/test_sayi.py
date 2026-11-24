"""TEYİT · test_sayi.py — Türkçe sayı/birim/tarih tuzak listesi        v1 · 2026-11-24
Örneklerin çoğu Adım 1 web incelemesinde KAP biçimlerinde gözlendi (değerler kurgusal/yuvarlak tutuldu)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from teyit.sayi import Birim, katla, sayilari_cikar

B = Birim


def tek(metin: str):
    s = sayilari_cikar(metin)
    assert len(s) == 1, [(metin[x.bas:x.son], x.birim) for x in s]
    return s[0]


@pytest.mark.parametrize("metin, deger, birim", [
    # --- yol haritasındaki çekirdek liste
    ("1.250.000,50 TL", "1250000.50", B.TL),
    ("1,2 milyar TL", "1200000000", B.TL),
    ("%0,7972", "0.7972", B.YUZDE),
    ("25.000.000 (Nominal TL)", "25000000", B.NOMINAL_TL),
    ("100.000 adet", "100000", B.ADET),
    ("0,0136764 TL", "0.0136764", B.TL),
    # --- Adım 1'de gözlenen biçimler
    ("4.930.000.000,000 TL", "4930000000", B.TL),                  # 3 ondalık hane
    ("238,16425", "238.16425", B.YOK),
    ("Geri Alıma Konu Pay Miktarı ( 40.000.000 Nominal TL)", "40000000", B.NOMINAL_TL),   # parantez + boşluk
    ("924.308,89-TL", "924308.89", B.TL),                         # '-' eksi değil
    ("birim pay değeri 0.1474188170477262 TL", "0.1474188170477262", B.TL),   # noktalı ondalık
    ("%233,33 artış", "233.33", B.YUZDE),
    ("Ödenecek Azami Tutar (TL) 1.000.000.000", "1000000000", B.TL),          # birim ÖNCE, etikette
    ("Sermayeye Oranı (%) 0,0006", "0.0006", B.YUZDE),
    ("Nakit Kar Payı- Brüt (TL) :0,5995203", "0.5995203", B.TL),
    # --- birim/ölçek varyantları
    ("yüzde 10", "10", B.YUZDE),
    ("12,5%", "12.5", B.YUZDE),
    ("3,4 milyon ABD Doları", "3400000", B.USD),
    ("2 MİLYAR TL", "2000000000", B.TL),                           # büyük harf İ
    ("750 bin adet", "750000", B.ADET),
    ("15 mn EUR", "15000000", B.EUR),
    ("₺1.500", "1500", B.TL),
    ("1,250,000.50 USD", "1250000.50", B.USD),                     # İngilizce biçim
    ("2026 yılı", "2026", B.YIL),
])
def test_tuzak_listesi(metin, deger, birim):
    s = tek(metin)
    assert s.deger == D(deger) and s.birim is birim


def test_tl_nominal_degerli_pay_nominaldir():
    s = sayilari_cikar("1 TL nominal değerli paya 0,5 TL brüt kar payı")
    assert [(x.deger, x.birim) for x in s] == [(D(1), B.NOMINAL_TL), (D("0.5"), B.TL)]


def test_belirsiz_tek_grup_iki_aday_tasir():
    s = tek("1.250 TL")
    assert s.belirsiz and s.adaylar == (D(1250), D("1.25"))
    v = tek("1,250 TL")
    assert v.belirsiz and v.adaylar == (D("1.25"), D(1250))     # Türkçe yorum önce


@pytest.mark.parametrize("metin, yyyymmdd", [
    ("14.07.2026", 20260714), ("1/9/2026", 20260901), ("2026-11-24", 20261124), ("14 Temmuz 2026", 20260714),
    ("3 Ağustos 2026'da", 20260803), ("31 ARALIK 2026", 20261231),
])
def test_tarihler_sayi_olarak_okunmaz(metin, yyyymmdd):
    s = tek(metin)
    assert s.birim is B.TARIH and s.deger == yyyymmdd


def test_gecersiz_tarih_tarih_degildir():
    assert all(x.birim is not B.TARIH for x in sayilari_cikar("31.02.2026"))


def test_saat_ve_isin_sayi_degil():
    assert sayilari_cikar("18:15:36") == []
    assert sayilari_cikar("B Grubu, TREEKIM00016") == []


def test_yil_araligi():
    s = sayilari_cikar("2026-2027 takvim yılları")
    assert [(x.deger, x.birim) for x in s] == [(D(2026), B.YIL), (D(2027), B.YIL)]


def test_hassasiyet_olcekle_carpilir():
    assert tek("1,2 milyar TL").kuantum == D("1E+8")
    assert tek("0,60 TL").kuantum == D("0.01")


def test_konum_ozgun_metne_gore():
    m = "Toplam 1.000.000 TL tutarında"
    s = tek(m)
    assert m[s.bas:s.son] == "1.000.000"


def test_katla_uzunluk_korur():
    m = "İSTANBUL ÇİFTÇİ Iğdır ŞUBAT"
    assert len(katla(m)) == len(m) and katla(m) == "istanbul ciftci igdir subat"


def test_cok_sayili_cumle():
    s = sayilari_cikar("14.07.2026 tarihli kararla 40.000.000 Nominal TL paya kadar, azami 1.000.000.000 TL "
                       "tutarında geri alım; işlem fiyatı 5,10 TL, sermayeye oranı %0,0006.")
    assert [(x.deger, x.birim) for x in s] == [
        (20260714, B.TARIH), (D(40000000), B.NOMINAL_TL), (D(1000000000), B.TL), (D("5.10"), B.TL),
        (D("0.0006"), B.YUZDE)]
