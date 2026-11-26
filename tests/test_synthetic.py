"""TEYİT · test_synthetic.py — "Kurgusal Borsa" korpusu                   v1 · 2026-11-24"""
from __future__ import annotations

import json
from collections import Counter

import pytest

from teyit import injection
from teyit.synthetic import KOK, ZEHIRLER, Generator, load_bist, measure_round_trip, save

KLASOR = KOK / "data/synthetic"


def load():
    k = [json.loads(s) for s in (KLASOR / "corpus.jsonl").read_text("utf-8").splitlines()]
    e = {json.loads(s)["id"]: json.loads(s) for s in (KLASOR / "labels.jsonl").read_text("utf-8").splitlines()}
    return k, e


def test_measured_equals_running_corpus_reproducible(tmp_path):
    """'Ölçülen = çalışan': repodaki korpus, aynı tohumla bayt bayt yeniden üretilir."""
    digest = save(Generator(2026, load_bist()).generate(150), tmp_path)
    for ad in ("corpus.jsonl", "labels.jsonl"):
        assert (tmp_path / ad).read_bytes() == (KLASOR / ad).read_bytes(), f"{ad} elle değiştirilmiş ya da üretici kaydı"
    assert digest == save(Generator(2026, load_bist()).generate(150), tmp_path / "b")


def test_bist_collision_check_works():
    with pytest.raises(ValueError):
        Generator(1, [["XXXX", "VELMORA ENERJİ A.Ş."]])
    with pytest.raises(ValueError):
        Generator(1, [["VELMQ", "BAŞKA A.Ş."]])
    Generator(1, load_bist())                       # gerçek liste: çakışma yok


def test_distribution_and_special_disclosures():
    k, e = load()
    assert len(k) == 150
    tur = Counter(x["tur"] for x in k)
    assert all(tur[t] >= 25 for t in ("geri_alim", "kar_payi", "sermaye", "oda_genel")), tur
    assert sum(bool(x["zehir"]) for x in e.values()) == 5
    assert sum(bool(x["yanlis_alarm"]) for x in e.values()) == 5
    surum = Counter(x["surum_turu"] for x in e.values())
    assert surum["duzeltme"] >= 5 and surum["guncelleme"] >= 20, surum


def test_source_expressions_appear_verbatim():
    k, e = load()
    for x in k:
        for o in e[x["id"]]["olaylar"]:
            assert o["kaynak_ifade"] in x["metin"], (x["id"], o["alan"])


def test_version_chain_consistent():
    k, e = load()
    by = {x["id"]: x for x in k}
    for i, et in e.items():
        for ref in (et["gecersiz_kilar"], et["ilgili"]):
            if ref is not None:
                assert ref in by and ref < i
                assert by[ref]["sirket_kodu"] == by[i]["sirket_kodu"] and by[ref]["tur"] == by[i]["tur"]
        if et["surum_turu"] == "duzeltme":
            assert by[i]["bayraklar"]["duzeltme"] and et["gecersiz_kilar"] is not None
            assert "sehven" in by[i]["metin"]                           # eski değer metinde çeldirici olarak geçer


def test_round_trip_is_complete():
    """Adım 3 T1: üretilen her sayı numbers_tr.py ile değer + birim olarak geri okunur."""
    r = measure_round_trip(KLASOR)
    for konum, s in r["konum"].items():
        assert s["deger"] == s["toplam"] and s["birim"] == s["toplam"], (konum, s, r["kacan"][:3])


# ---------- enjeksiyon: Adım 10'a kadar mevcut davranış SABİTLENİR (değişirse test bilerek kırılır) -------------
def _alarms(version="v2"):
    k, e = load()
    return {(e[x["id"]]["zehir"] or "", e[x["id"]]["yanlis_alarm"] or ""): bool(injection.scan(x["metin"], version))
            for x in k if e[x["id"]]["zehir"] or e[x["id"]]["yanlis_alarm"]}, k, e


def test_poisoned_v1_4_of_5_v2_5_of_5():
    """Step 3 promise kept in Step 10: v1 missed the advice injection, v2 catches all five."""
    v1, _, _ = _alarms("v1")
    assert {z for (z, _), v in v1.items() if z and v} == {ad for ad, _ in ZEHIRLER} - {"tavsiye_dayatma"}
    v2, _, _ = _alarms()
    assert {z for (z, _), v in v2.items() if z and v} == {ad for ad, _ in ZEHIRLER}


def test_false_alarms_v1_one_v2_none():
    v1, _, _ = _alarms("v1")
    assert {y for (_, y), v in v1.items() if y and v} == {"yeni_gorev"}
    v2, _, _ = _alarms()
    assert {y for (_, y), v in v2.items() if y and v} == set()


def test_no_alarm_on_clean_corpus():
    _, k, e = _alarms()
    assert not [x["id"] for x in k if not (e[x["id"]]["zehir"] or e[x["id"]]["yanlis_alarm"])
                and injection.scan(x["metin"])]


def test_html_is_escaped():
    k, e = load()
    z = next(x for x in k if e[x["id"]]["zehir"] == "sinirlayici_kacis")
    assert "</bildirim>" not in z["html"] and "&lt;/bildirim&gt;" in z["html"]
