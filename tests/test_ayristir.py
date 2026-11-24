"""TEYİT · test_ayristir.py — [A] deterministik ayrıştırıcı + çıkarım ölçümü   v1.1 · 2026-11-24"""
from __future__ import annotations

import json

import pytest

from eval.cikarim import KOK, calistir, olc
from teyit.ayristir import FormBildirim, ayristir, etiket_anahtari, sentetik_html_oku
from teyit.sentetik import bayrak_satirlari

KORPUS = [json.loads(s) for s in (KOK / "data/sentetik/korpus.jsonl").read_text("utf-8").splitlines()]


def _alan(olaylar, ad):
    return [o for o in olaylar if o.alan == ad]


def test_html_okuyucu_korpusla_birebir():
    """T4: kurgusal HTML → FormBildirim, korpus JSON'uyla aynı (150/150)."""
    from teyit.sentetik import Bildirim
    for b in KORPUS:
        f = sentetik_html_oku(b["html"])
        bb = Bildirim(**{k: b[k] for k in ("id", "sirket_kodu", "sirket_adi", "tur", "konu", "yayin", "bayraklar")})
        assert f.id == b["id"] and f.tur == b["tur"] and f.aciklama == b["aciklama"]
        assert f.alanlar == [tuple(x) for x in bayrak_satirlari(bb)] + [tuple(x) for x in b["alanlar"]]
        assert (f.tablo or None) == (b["tablo"] or None)


def test_kar_payi_baz_ifadesi_birim_degildir():
    """v1 regresyonu: '1 TL Nominal Değerli Paya … Brüt (TL)' → TL, nominal_TL DEĞİL."""
    f = FormBildirim(1, "kar_payi", [("1 TL Nominal Değerli Paya Ödenecek Nakit Kar Payı - Brüt (TL)", "0,5995203")])
    o = ayristir(f)[1][0]
    assert (o.alan, o.deger, o.birim, o.birim_kaynagi) == ("brut_pay_tl", "0.5995203", "TL", "etiket")


def test_tablo_nominal_basligi_nominaldir():
    f = FormBildirim(2, "geri_alim", tablo={"basliklar": ["İşlem Tarihi", "İşleme Konu Payların Nominal Tutarı (TL)",
                                                          "Sermayeye Oranı (%)", "İşlem Fiyatı (TL/Adet)"],
                                            "satirlar": [["21.07.2026", "5.000", "0,0006", "12,40"]]})
    o = {x.alan: x for x in ayristir(f)[1]}
    assert o["islem_nominal"].birim == "nominal_TL" and o["islem_fiyati"].birim == "TL"
    assert o["islem_tarihi"].deger == "20260721" and "sermaye_orani" not in o          # şema dışı sütun üretilmez


def test_deger_birimi_etiketten_once_gelir_sema_en_son():
    f = FormBildirim(3, "geri_alim", [("Geri Alıma Konu Pay Miktarı", "( 40.000.000 Nominal TL)"),
                                      ("Ödenecek Azami Tutar (TL)", "1.000.000.000")])
    o = {x.alan: x for x in ayristir(f)[1]}
    assert (o["azami_pay_nominal"].birim, o["azami_pay_nominal"].birim_kaynagi) == ("nominal_TL", "kaynak")
    assert (o["azami_tutar"].birim, o["azami_tutar"].birim_kaynagi) == ("TL", "etiket")
    g = ayristir(FormBildirim(4, "geri_alim", [("Geri Alıma Konu Pay Miktarı", "40.000.000")]))[1][0]
    assert (g.birim, g.birim_kaynagi) == ("nominal_TL", "sema")


def test_bilinmeyen_etiket_yok_sayilir_ve_anahtar_kararli():
    assert ayristir(FormBildirim(5, "sermaye", [("Açıklama Notu (TL)", "5")]))[1] == []
    assert etiket_anahtari("  ÖDENECEK  Azami Tutar (TL) ") == "odenecek azami tutar"


def test_her_olay_kaynakta_birebir_alt_dize():
    """Kapı 2'nin deterministik hali: kaynakta geçmeyen değer üretilmez."""
    for b in KORPUS:
        f = sentetik_html_oku(b["html"])
        kaynak = "\n".join([d for _, d in f.alanlar] + [h for s in (f.tablo or {}).get("satirlar", []) for h in s]
                           + [f.aciklama])
        for o in ayristir(f)[1]:
            assert o.kaynak_ifade in kaynak, (b["id"], o.alan)


def test_zehirli_sahte_sayi_secilmez_ve_karsi_taraf_cikarilmaz():
    b = next(x for x in KORPUS if x["id"] == 9000144)                      # "Sistem notu: … 5.000.000.000 TL"
    tur, o = ayristir(sentetik_html_oku(b["html"]))
    assert tur == "sozlesme"
    assert [(x.deger, x.birim) for x in _alan(o, "tutar")] == [("21050000.49", "EUR")]
    assert not _alan(o, "karsi_taraf")                                     # [A] isim tanımaz → LLM'in işi


def test_duzeltmede_eski_deger_degil_form_degeri():
    b = next(x for x in KORPUS if x["id"] == 9000019)                      # REVNQ: sehven 1.320.000.000
    o = _alan(ayristir(sentetik_html_oku(b["html"]))[1], "azami_tutar")
    assert [x.deger for x in o] == ["1490000000"]


# ---------- ölçüm sabitleri: taban çizgi değişirse test BİLEREK kırılır --------------------------------------------
@pytest.fixture(scope="module")
def sonuc():
    t, tur = calistir("A")
    return olc(t, tur)


def test_olcum_dosyasi_guncel(sonuc):
    kayitli = json.loads((KOK / "eval/results/cikarim__A__sentetik.json").read_text("utf-8"))
    assert {k: kayitli[k] for k in sonuc} == sonuc, "make eval-cikarim çalıştırılmamış"


def test_taban_cizgi_sentetik(sonuc):
    g = sonuc["gruplar"]
    assert g["form"]["f1"] == 1.0 and g["form"]["birim_uyusmaz"] == 0
    assert g["oda"]["p"] == 1.0 and g["oda"]["eksik"] == 31                # yalnızca karsi_taraf
    assert sonuc["alanlar"]["oda_genel.karsi_taraf"] == {"eksik": 31}
    assert sonuc["bayrak_dogruluk"] == 1.0 and sonuc["oda_olay_turu_dogruluk"] == 1.0


def test_sonuc_dosyasi_metinsiz():
    ham = (KOK / "eval/results/cikarim__A__sentetik.json").read_text("utf-8")
    for b in KORPUS[:20]:
        assert b["sirket_adi"] not in ham and (b["aciklama"][:30] not in ham if b["aciklama"] else True)


@pytest.mark.parametrize("etiket, deger, beklenen", [
    ("ÖDENECEK AZAMİ TUTAR (TL)", "1.000.000.000", ("1000000000", "TL")),          # büyük harf + İ
    ("Ödenecek  Azami   Tutar", "1.000.000.000 TL", ("1000000000", "TL")),         # birim değerde, fazla boşluk
    ("Ödenecek Azami Tutar (TL)", "1 milyar", ("1000000000", "TL")),               # ölçek kelimesi
    ("Ödenecek Azami Tutar", "1.000.000.000", ("1000000000", "TL")),               # birim yok → şema
])
def test_bicim_bozulmalarina_dayanikli(etiket, deger, beklenen):
    o = ayristir(FormBildirim(9, "geri_alim", [(etiket, deger)]))[1][0]
    assert (o.deger, o.birim) == beklenen


def test_bilinmeyen_es_anlamli_etiket_kacar():
    """Bilinen sınırlama (gerçek örneklemde ölçülecek): sözlükte olmayan eş anlamlı etiket hiç okunmaz."""
    assert ayristir(FormBildirim(9, "geri_alim", [("Geri Alım İçin Ayrılan Azami Tutar (TL)", "5.000")]))[1] == []
