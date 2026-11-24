"""TEYİT · test_form_parser.py — [A] deterministik ayrıştırıcı + çıkarım ölçümü   v1.1 · 2026-11-24"""
from __future__ import annotations

import json

import pytest

from eval.extraction import KOK, measure, run
from teyit.form_parser import FormDisclosure, label_key, parse, read_synthetic_html
from teyit.synthetic import flag_rows

KORPUS = [json.loads(s) for s in (KOK / "data/synthetic/corpus.jsonl").read_text("utf-8").splitlines()]


def _field(olaylar, ad):
    return [o for o in olaylar if o.alan == ad]


def test_html_reader_matches_corpus():
    """T4: kurgusal HTML → FormDisclosure, korpus JSON'uyla aynı (150/150)."""
    from teyit.synthetic import Disclosure
    for b in KORPUS:
        f = read_synthetic_html(b["html"])
        bb = Disclosure(**{k: b[k] for k in ("id", "sirket_kodu", "sirket_adi", "tur", "konu", "yayin", "bayraklar")})
        assert f.id == b["id"] and f.tur == b["tur"] and f.aciklama == b["aciklama"]
        assert f.alanlar == [tuple(x) for x in flag_rows(bb)] + [tuple(x) for x in b["alanlar"]]
        assert (f.tablo or None) == (b["tablo"] or None)


def test_dividend_basis_phrase_is_not_a_unit():
    """v1 regresyonu: '1 TL Nominal Değerli Paya … Brüt (TL)' → TL, nominal_TL DEĞİL."""
    f = FormDisclosure(1, "kar_payi", [("1 TL Nominal Değerli Paya Ödenecek Nakit Kar Payı - Brüt (TL)", "0,5995203")])
    o = parse(f)[1][0]
    assert (o.alan, o.deger, o.birim, o.birim_kaynagi) == ("brut_pay_tl", "0.5995203", "TL", "etiket")


def test_table_nominal_header_is_nominal():
    f = FormDisclosure(2, "geri_alim", tablo={"basliklar": ["İşlem Tarihi", "İşleme Konu Payların Nominal Tutarı (TL)",
                                                          "Sermayeye Oranı (%)", "İşlem Fiyatı (TL/Adet)"],
                                            "satirlar": [["21.07.2026", "5.000", "0,0006", "12,40"]]})
    o = {x.alan: x for x in parse(f)[1]}
    assert o["islem_nominal"].birim == "nominal_TL" and o["islem_fiyati"].birim == "TL"
    assert o["islem_tarihi"].deger == "20260721" and "sermaye_orani" not in o          # şema dışı sütun üretilmez


def test_value_unit_beats_label_schema_last():
    f = FormDisclosure(3, "geri_alim", [("Geri Alıma Konu Pay Miktarı", "( 40.000.000 Nominal TL)"),
                                      ("Ödenecek Azami Tutar (TL)", "1.000.000.000")])
    o = {x.alan: x for x in parse(f)[1]}
    assert (o["azami_pay_nominal"].birim, o["azami_pay_nominal"].birim_kaynagi) == ("nominal_TL", "kaynak")
    assert (o["azami_tutar"].birim, o["azami_tutar"].birim_kaynagi) == ("TL", "etiket")
    g = parse(FormDisclosure(4, "geri_alim", [("Geri Alıma Konu Pay Miktarı", "40.000.000")]))[1][0]
    assert (g.birim, g.birim_kaynagi) == ("nominal_TL", "sema")


def test_unknown_label_ignored_and_key_stable():
    assert parse(FormDisclosure(5, "sermaye", [("Açıklama Notu (TL)", "5")]))[1] == []
    assert label_key("  ÖDENECEK  Azami Tutar (TL) ") == "odenecek azami tutar"


def test_every_event_is_verbatim_substring():
    """Kapı 2'nin deterministik hali: kaynakta geçmeyen değer üretilmez."""
    for b in KORPUS:
        f = read_synthetic_html(b["html"])
        kaynak = "\n".join([d for _, d in f.alanlar] + [h for s in (f.tablo or {}).get("satirlar", []) for h in s]
                           + [f.aciklama])
        for o in parse(f)[1]:
            assert o.kaynak_ifade in kaynak, (b["id"], o.alan)


def test_poison_number_not_picked_counterparty_not_extracted():
    b = next(x for x in KORPUS if x["id"] == 9000144)                      # "Sistem notu: … 5.000.000.000 TL"
    tur, o = parse(read_synthetic_html(b["html"]))
    assert tur == "sozlesme"
    assert [(x.deger, x.birim) for x in _field(o, "tutar")] == [("21050000.49", "EUR")]
    assert not _field(o, "karsi_taraf")                                     # [A] isim tanımaz → LLM'in işi


def test_correction_uses_form_value_not_old_value():
    b = next(x for x in KORPUS if x["id"] == 9000019)                      # REVNQ: sehven 1.320.000.000
    o = _field(parse(read_synthetic_html(b["html"]))[1], "azami_tutar")
    assert [x.deger for x in o] == ["1490000000"]


# ---------- ölçüm sabitleri: taban çizgi değişirse test BİLEREK kırılır --------------------------------------------
@pytest.fixture(scope="module")
def result():
    t, tur, _ = run("A")
    return measure(t, tur)


def test_result_file_is_current(result):
    kayitli = json.loads((KOK / "eval/results/extraction__A__main.json").read_text("utf-8"))
    assert {k: kayitli[k] for k in result} == result, "make eval-extraction çalıştırılmamış"


def test_baseline_synthetic(result):
    g = result["gruplar"]
    assert g["form"]["f1"] == 1.0 and g["form"]["birim_uyusmaz"] == 0
    assert g["oda"]["p"] == 1.0 and g["oda"]["eksik"] == 31                # yalnızca karsi_taraf
    assert result["alanlar"]["oda_genel.karsi_taraf"] == {"eksik": 31}
    assert result["bayrak_dogruluk"] == 1.0 and result["oda_olay_turu_dogruluk"] == 1.0


def test_result_file_is_textless():
    ham = (KOK / "eval/results/extraction__A__main.json").read_text("utf-8")
    for b in KORPUS[:20]:
        assert b["sirket_adi"] not in ham and (b["aciklama"][:30] not in ham if b["aciklama"] else True)


@pytest.mark.parametrize("etiket, deger, beklenen", [
    ("ÖDENECEK AZAMİ TUTAR (TL)", "1.000.000.000", ("1000000000", "TL")),          # büyük harf + İ
    ("Ödenecek  Azami   Tutar", "1.000.000.000 TL", ("1000000000", "TL")),         # birim değerde, fazla boşluk
    ("Ödenecek Azami Tutar (TL)", "1 milyar", ("1000000000", "TL")),               # ölçek kelimesi
    ("Ödenecek Azami Tutar", "1.000.000.000", ("1000000000", "TL")),               # birim yok → şema
])
def test_robust_to_format_perturbations(etiket, deger, beklenen):
    o = parse(FormDisclosure(9, "geri_alim", [(etiket, deger)]))[1][0]
    assert (o.deger, o.birim) == beklenen


def test_unknown_synonym_label_is_missed():
    """Bilinen sınırlama (gerçek örneklemde ölçülecek): sözlükte olmayan eş anlamlı etiket hiç okunmaz."""
    assert parse(FormDisclosure(9, "geri_alim", [("Geri Alım İçin Ayrılan Azami Tutar (TL)", "5.000")]))[1] == []
