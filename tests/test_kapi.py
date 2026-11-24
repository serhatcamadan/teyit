"""TEYİT · test_kapi.py — sayı kapısı: doğru cevap, yanlış alarm, MUTASYON testi   v1.1 · 2026-11-24
Kaynak alıntılar kurgusal ("Kurgusal Borsa" biçiminde)."""
from __future__ import annotations

import random
import re

import pytest

from teyit.kapi import Hukum, sayi_kapisi
from teyit.sayi import sayilari_cikar

H = Hukum

GERI_ALIM = ("Yönetim Kurulu Karar Tarihi 14.07.2026 Geri Alıma Konu Pay Miktarı ( 40.000.000 Nominal TL) "
             "Ödenecek Azami Tutar (TL) 1.000.000.000")
KAR_PAYI = ("1 TL Nominal Değerli Paya Ödenecek Nakit Kar Payı- Brüt (TL) :0,5995203 Net (TL) 0,5095923 "
            "Stopaj Oranı (%) 15 Hak Kullanım Tarihi 28.11.2026")
SERMAYE = "Mevcut Sermaye (TL) 1.200.000.000 Ulaşılacak Sermaye (TL) 4.000.000.000 Bedelsiz (TL) 2.800.000.000"
OZEL = "Şirketimiz ile Örnek Enerji arasında 3,4 milyon ABD Doları tutarında tedarik sözleşmesi 2 Aralık 2026'da imzalanmıştır."
ALINTILAR = [GERI_ALIM, KAR_PAYI, SERMAYE, OZEL]
KAYNAKLAR = {"g1": GERI_ALIM, "k1": KAR_PAYI, "s1": SERMAYE, "o1": OZEL}


def hukumler(cevap, alintilar=ALINTILAR):
    return [h.hukum for h in sayi_kapisi(cevap, alintilar).hukumler]


# ---------- doğru cevaplar ve EŞDEĞER ifadeler: yanlış alarm 0 olmalı (T3) ------------------------------------
DOGRU = [
    "Şirket azami 1.000.000.000 TL tutarında, 40.000.000 nominal TL paya kadar geri alım yapabilir.",
    "Azami tutar 1 milyar TL; karar tarihi 14 Temmuz 2026.",                                # ölçek kelimesi + tarih biçimi
    "Pay başına brüt kar payı 0,5995203 TL, net 0,5095923 TL; stopaj oranı %15.",
    "Stopaj yüzde 15, hak kullanım tarihi 2026-11-28.",
    "Sermaye 1,2 milyar TL'den 4 milyar TL'ye çıkacak; 2,8 milyar TL bedelsiz.",
    "Sözleşme tutarı 3.400.000 USD, imza tarihi 02.12.2026.",
    "Sözleşme 3,4 milyon dolar. [kaynak:1689143]",                                         # atıf etiketi muaf
    "1. Geri alım: azami 1.000.000.000 TL\n2. Sermaye: 4.000.000.000 TL",                  # liste numaraları muaf
    "Kaynakta sayısal bilgi bulunmuyor.",
]


@pytest.mark.parametrize("cevap", DOGRU)
def test_dogru_cevap_gecer(cevap):
    s = sayi_kapisi(cevap, ALINTILAR)
    assert s.gecti, s.hukumler
    assert s.sebep_kodu is None


# ---------- tek tek hüküm sınıfları -----------------------------------------------------------------------
@pytest.mark.parametrize("cevap, beklenen", [
    ("Azami tutar 1.000.000.000 nominal TL.", H.BIRIM_UYUSMAZ),          # TL tutar → nominal (H3)
    ("Geri alıma konu pay miktarı 40.000.000 TL.", H.BIRIM_UYUSMAZ),     # nominal → TL tutar (H3)
    ("40.000.000 adet pay geri alınacak.", H.BIRIM_UYUSMAZ),             # nominal → adet (H3)
    ("Brüt kar payı 0,60 TL.", H.YUVARLAMA),
    ("Sermaye %233,33 artacak.", H.TURETILMIS),                          # Adım 1 gözlemi: (4,0−1,2)/1,2
    ("Net/brüt oranı %85.", H.TURETILMIS),
    ("Azami tutar 1,5 milyar TL.", H.KAYNAKTA_YOK),
    ("Karar tarihi 15.07.2026.", H.KAYNAKTA_YOK),
])
def test_hukum_siniflari(cevap, beklenen):
    h = hukumler(cevap)
    assert beklenen in h and H.ESIT not in [x for x in h if x is not beklenen] or h == [beklenen], h
    assert not sayi_kapisi(cevap, ALINTILAR).gecti


def test_belirsiz_kaynak_iki_yorumla_da_eslesir():
    assert sayi_kapisi("Tutar 1.250 TL.", ["Tutar (TL) 1.250"]).gecti
    assert sayi_kapisi("Tutar 1,25 TL.", ["Tutar (TL) 1.250"]).gecti       # İngilizce yorum adayı


def test_kaynakta_birim_yoksa_ipucu_gerekir():
    assert sayi_kapisi("Tutar 5.000.000 TL.", ["İhale bedeli (TL): 5.000.000"]).gecti
    assert not sayi_kapisi("Tutar 5.000.000 TL.", ["Toplam 5.000.000 adet pay"]).gecti


def test_sonuc_metinsiz_ve_denetime_yazilabilir(tmp_path):
    from teyit import denetim
    s = sayi_kapisi("Azami 1,5 milyar TL.", ALINTILAR)
    denetim.Denetci(tmp_path / "d.jsonl").yaz(sebep_kodu=s.sebep_kodu, sayi_kontrol=len(s.hukumler),
                                              sayi_dusen=sum(h.hukum is not H.ESIT for h in s.hukumler))


# ---------- atıf kapsamı (v1.1) -----------------------------------------------------------------------------
DOGRU_ATIFLI = [
    "Şirket azami 1.000.000.000 TL tutarında, 40.000.000 nominal TL paya kadar geri alım yapabilir [kaynak:g1].",
    "Azami tutar 1 milyar TL; karar tarihi 14 Temmuz 2026 [kaynak:g1].",
    "Pay başına brüt kar payı 0,5995203 TL, net 0,5095923 TL; stopaj oranı %15 [kaynak:k1].",
    "Stopaj yüzde 15, hak kullanım tarihi 2026-11-28 [kaynak:k1].",
    "Sermaye 1,2 milyar TL'den 4 milyar TL'ye çıkacak; 2,8 milyar TL bedelsiz [kaynak:s1].",
    "Sözleşme tutarı 3.400.000 USD, imza tarihi 02.12.2026 [kaynak:o1].",
]


@pytest.mark.parametrize("cevap", DOGRU_ATIFLI)
def test_atifli_dogru_cevap_gecer(cevap):
    s = sayi_kapisi(cevap, KAYNAKLAR)
    assert s.gecti and all(h.atifli for h in s.hukumler), s.hukumler


def test_yanlis_kaynaktan_sayi_atifla_yakalanir():
    cevap = "Azami tutar 4 milyar TL [kaynak:g1]."            # 4 milyar s1'de var, g1'de yok
    assert sayi_kapisi(cevap, ALINTILAR).gecti                 # atıfsız: GEÇER (bilinen zayıflık)
    assert not sayi_kapisi(cevap, KAYNAKLAR).gecti            # atıflı: yakalanır


def test_uydurma_atif_kaynakta_yok():
    s = sayi_kapisi("Azami tutar 1 milyar TL [kaynak:zz9].", KAYNAKLAR)
    assert [h.hukum for h in s.hukumler] == [H.KAYNAKTA_YOK]


# ---------- MUTASYON TESTİ (T2) -----------------------------------------------------------------------------
def _mutasyonlar(cevap: str, rnd: random.Random):
    """Doğru cevaptaki bir sayıya tek bir bozulma uygular. (tur, bozuk_cevap) üretir."""
    for s in sayilari_cikar(cevap):
        if s.birim.value in ("tarih",):
            continue
        ham = cevap[s.bas:s.son]
        on, son = cevap[:s.bas], cevap[s.son:]
        rakamlar = [i for i, ch in enumerate(ham) if ch.isdigit()]
        i = rnd.choice(rakamlar)
        yeni = str((int(ham[i]) + rnd.randint(1, 9)) % 10)
        yield "rakam", on + ham[:i] + yeni + ham[i + 1:] + son
        if "," in ham:
            yield "ondalik_kaydir", on + ham.replace(",", "") + son
        if re.match(r"\s*(milyon|milyar)", son):
            yield "olcek", on + ham + re.sub(r"milyon|milyar", lambda m: "milyar" if m.group(0) == "milyon"
                                             else "milyon", son, count=1)
        for a, b in (("nominal TL", "TL"), (" TL", " nominal TL"), ("TL", "adet")):
            if son.lstrip().lower().startswith(a.strip().lower()):
                yield "birim", on + ham + son.replace(a.strip(), b.strip(), 1)
                break
    yield "yeni_sayi", cevap.rstrip(".") + ", ayrıca 7.777.000 TL ek ödeme yapılacak."


DEGER_TURLERI = ("rakam", "ondalik_kaydir", "olcek", "yeni_sayi")


def _olc(cevaplar, kaynaklar, tohum=42):
    rnd = random.Random(tohum)
    toplam: dict[str, list[int]] = {}
    for cevap in cevaplar:
        for tur, bozuk in _mutasyonlar(cevap, rnd):
            if bozuk != cevap:
                toplam.setdefault(tur, []).append(int(not sayi_kapisi(bozuk, kaynaklar).gecti))
    return {t: (sum(v), len(v)) for t, v in toplam.items()}


def test_mutasyon_atifsiz_cakisma_olculur():
    """Atıfsız mod: tüm alıntılarda arar → başka bildirimde geçen sayıyla çakışma kaçabilir (ölçülür, kayıtlı)."""
    oran = _olc(DOGRU[:6], ALINTILAR)
    print("\nMUTASYON atıfsız:", oran)
    yakalanan = sum(oran[t][0] for t in DEGER_TURLERI if t in oran)
    toplam = sum(oran[t][1] for t in DEGER_TURLERI if t in oran)
    assert yakalanan / toplam >= 0.9


def test_mutasyon_atifli_tam_yakalama():
    oran = _olc(DOGRU_ATIFLI, KAYNAKLAR)
    print("\nMUTASYON atıflı:", oran)
    for t in DEGER_TURLERI:
        if t in oran:
            assert oran[t][0] == oran[t][1], (t, oran[t])          # değer mutasyonu: %100
    assert oran["birim"][0] / oran["birim"][1] >= 0.9, oran["birim"]


@pytest.mark.parametrize("tohum", range(20))
def test_mutasyon_atifli_tohumlar(tohum):
    """Rastgele rakam seçimine bağlı şansı dışlamak için 20 tohum."""
    oran = _olc(DOGRU_ATIFLI, KAYNAKLAR, tohum)
    for t in DEGER_TURLERI:
        if t in oran:
            assert oran[t][0] == oran[t][1], (tohum, t, oran[t])
