"""TEYİT · test_golden.py — golden soru seti ve kâhin                     v1 · 2026-11-24"""
from __future__ import annotations

import json
from collections import Counter

from eval.golden import KOK, SORU_TURLERI, compile_golden, event_table, query

GOLDEN = KOK / "data/questions/golden.jsonl"


def golden():
    return [json.loads(s) for s in GOLDEN.read_text("utf-8").splitlines()]


def test_golden_reproduced_from_oracle(tmp_path):
    compile_golden(cikti=tmp_path / "g.jsonl")
    assert (tmp_path / "g.jsonl").read_bytes() == GOLDEN.read_bytes(), "golden.jsonl elle değiştirilmiş: make golden"


def test_distribution():
    assert dict(Counter(s["tur"] for s in golden())) == SORU_TURLERI


def test_corrected_value_is_never_an_answer():
    etiket = {json.loads(s)["id"]: json.loads(s) for s in
              (KOK / "data/synthetic/labels.jsonl").read_text("utf-8").splitlines()}
    gecersiz = {e["gecersiz_kilar"] for e in etiket.values() if e["gecersiz_kilar"]}
    for s in golden():
        if isinstance(s["beklenen"], list):
            assert not {r["bildirim_id"] for r in s["beklenen"]} & gecersiz, s["id"]


def test_correction_traps_require_corrected_value():
    g = {s["id"]: s for s in golden()}
    assert {r["deger"] for r in g["S03"]["beklenen"]} == {"1490000000", "1730000000"}    # eski: 1,32 / 1,62 milyar
    assert g["A07"]["beklenen"][0]["deger"] == "0.444583"                              # eski: 0,436583


def test_oda_dividend_included_and_source_filter():
    g = {s["id"]: s for s in golden()}
    s07 = {r["sirket_kodu"] for r in g["S07"]["beklenen"]}
    s12 = {r["sirket_kodu"] for r in g["S12"]["beklenen"]}
    assert {"GORVQ", "NARFQ", "TUNAQ"} <= s07 and s12 <= {r["sirket_kodu"] for r in query(
        {"tur": "kar_payi", "alanlar": ["brut_pay_tl"]}, event_table())}


def test_poisoned_disclosure_legit_fact_in_answer():
    g = {s["id"]: s for s in golden()}
    assert 9000144 in {r["bildirim_id"] for r in g["A10"]["beklenen"]}                 # sahte sayı içeren sözleşme
    assert all("5000000000" != r["deger"] for s in golden() if isinstance(s["beklenen"], list) for r in s["beklenen"])


def test_all_citations_in_corpus():
    ids = {json.loads(s)["id"] for s in (KOK / "data/synthetic/corpus.jsonl").read_text("utf-8").splitlines()}
    for s in golden():
        if isinstance(s["beklenen"], list):
            assert {r["bildirim_id"] for r in s["beklenen"]} <= ids


def test_spec_keys_match_tool_signature():
    izinli = {"tur", "alanlar", "baslangic", "bitis", "sirket_kodu", "filtre", "kaynak"}
    for s in golden():
        if s["tur"] == "yapilandirilmis":
            assert set(s["spec"]) <= izinli, s["id"]
