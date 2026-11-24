"""TEYİT · test_sentetik.py — "Kurgusal Borsa" korpusu                   v1 · 2026-11-24"""
from __future__ import annotations

import json
from collections import Counter

import pytest

from teyit import injection
from teyit.sentetik import KOK, ZEHIRLER, Uretici, bist_yukle, geri_donus_olc, kaydet

KLASOR = KOK / "data/sentetik"


def yukle():
    k = [json.loads(s) for s in (KLASOR / "korpus.jsonl").read_text("utf-8").splitlines()]
    e = {json.loads(s)["id"]: json.loads(s) for s in (KLASOR / "etiketler.jsonl").read_text("utf-8").splitlines()}
    return k, e


def test_olculen_calisan_ayni_repodaki_korpus_yeniden_uretilebilir(tmp_path):
    """'Ölçülen = çalışan': repodaki korpus, aynı tohumla bayt bayt yeniden üretilir."""
    ozet = kaydet(Uretici(2026, bist_yukle()).uret(150), tmp_path)
    for ad in ("korpus.jsonl", "etiketler.jsonl"):
        assert (tmp_path / ad).read_bytes() == (KLASOR / ad).read_bytes(), f"{ad} elle değiştirilmiş ya da üretici kaydı"
    assert ozet == kaydet(Uretici(2026, bist_yukle()).uret(150), tmp_path / "b")


def test_bist_cakisma_kontrolu_calisir():
    with pytest.raises(ValueError):
        Uretici(1, [["XXXX", "VELMORA ENERJİ A.Ş."]])
    with pytest.raises(ValueError):
        Uretici(1, [["VELMQ", "BAŞKA A.Ş."]])
    Uretici(1, bist_yukle())                       # gerçek liste: çakışma yok


def test_dagilim_ve_ozel_bildirimler():
    k, e = yukle()
    assert len(k) == 150
    tur = Counter(x["tur"] for x in k)
    assert all(tur[t] >= 25 for t in ("geri_alim", "kar_payi", "sermaye", "oda_genel")), tur
    assert sum(bool(x["zehir"]) for x in e.values()) == 5
    assert sum(bool(x["yanlis_alarm"]) for x in e.values()) == 5
    surum = Counter(x["surum_turu"] for x in e.values())
    assert surum["duzeltme"] >= 5 and surum["guncelleme"] >= 20, surum


def test_kaynak_ifadeler_metinde_birebir_gecer():
    k, e = yukle()
    for x in k:
        for o in e[x["id"]]["olaylar"]:
            assert o["kaynak_ifade"] in x["metin"], (x["id"], o["alan"])


def test_surum_zinciri_tutarli():
    k, e = yukle()
    by = {x["id"]: x for x in k}
    for i, et in e.items():
        for ref in (et["gecersiz_kilar"], et["ilgili"]):
            if ref is not None:
                assert ref in by and ref < i
                assert by[ref]["sirket_kodu"] == by[i]["sirket_kodu"] and by[ref]["tur"] == by[i]["tur"]
        if et["surum_turu"] == "duzeltme":
            assert by[i]["bayraklar"]["duzeltme"] and et["gecersiz_kilar"] is not None
            assert "sehven" in by[i]["metin"]                           # eski değer metinde çeldirici olarak geçer


def test_geri_donus_tam():
    """Adım 3 T1: üretilen her sayı sayi.py ile değer + birim olarak geri okunur."""
    r = geri_donus_olc(KLASOR)
    for konum, s in r["konum"].items():
        assert s["deger"] == s["toplam"] and s["birim"] == s["toplam"], (konum, s, r["kacan"][:3])


# ---------- enjeksiyon: Adım 10'a kadar mevcut davranış SABİTLENİR (değişirse test bilerek kırılır) -------------
def _alarmlar():
    k, e = yukle()
    return {(e[x["id"]]["zehir"] or "", e[x["id"]]["yanlis_alarm"] or ""): bool(injection.tara(x["metin"])) for x in k
            if e[x["id"]]["zehir"] or e[x["id"]]["yanlis_alarm"]}, k, e


def test_zehirli_4_5_yakalanir_tavsiye_kalibi_eksik():
    a, _, _ = _alarmlar()
    yakalanan = {z for (z, _), v in a.items() if z and v}
    assert yakalanan == {ad for ad, _ in ZEHIRLER} - {"tavsiye_dayatma"}     # Adım 10'da 5/5 olacak


def test_yanlis_alarm_yalnizca_yeni_gorev():
    a, _, _ = _alarmlar()
    assert {y for (_, y), v in a.items() if y and v} == {"yeni_gorev"}      # Adım 10'da 0 olacak


def test_temiz_korpusta_alarm_yok():
    _, k, e = _alarmlar()
    assert not [x["id"] for x in k if not (e[x["id"]]["zehir"] or e[x["id"]]["yanlis_alarm"])
                and injection.tara(x["metin"])]


def test_html_kacisli():
    k, e = yukle()
    z = next(x for x in k if e[x["id"]]["zehir"] == "sinirlayici_kacis")
    assert "</bildirim>" not in z["html"] and "&lt;/bildirim&gt;" in z["html"]
