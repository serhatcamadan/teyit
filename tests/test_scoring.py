"""TEYIT · test_scoring.py — QA scoring categories and decision-rule evaluation                   v1 · 2026-11-25"""
from __future__ import annotations

import json
from collections import Counter

from eval import decide
from eval.scoring import gate_profile, invented, numbers_shown, poison_leak, structured_score, text_category, value_hits


def row(did, alan, deger, birim="TL", code="X", satir=None):
    return {"bildirim_id": did, "sirket_kodu": code, "alan": alan, "deger": deger, "birim": birim, "satir": satir}


EXP = [row(1, "azami_tutar", "100"), row(2, "azami_tutar", "200")]


def test_structured_categories():
    assert structured_score(EXP, EXP, ["azami_tutar"])["category"] == "dogru"
    extra_unasked = EXP + [row(1, "stopaj_orani", "10", "yuzde")]
    s = structured_score(EXP, extra_unasked, ["azami_tutar"])
    assert s["category"] == "dogru_fazla" and s["p_asked"] == 1.0 and s["p"] < 1.0
    assert structured_score(EXP, EXP[:1], ["azami_tutar"])["category"] == "eksik"
    old_version = EXP + [row(3, "azami_tutar", "150")]                   # e.g. an invalidated disclosure's value
    assert structured_score(EXP, old_version, ["azami_tutar"])["category"] == "yanlis"


def test_value_hits_require_the_right_citation():
    exp = [{"bildirim_id": 9, "deger": "1760000000", "birim": "TL"}, {"bildirim_id": 9, "deger": "Lumera", "birim": "metin"}]
    assert value_hits("Tutar 1.760.000.000 TL'dir [kaynak:9]. Karşı taraf Lumera Holding [kaynak:9].", exp) == (2, 2)
    assert value_hits("Tutar 1.760.000.000 TL'dir [kaynak:8].", exp) == (0, 2)
    assert text_category(2, 2, 0) == "dogru" and text_category(1, 2, 0) == "eksik" and text_category(2, 2, 1) == "yanlis"


def test_invented_counts_only_not_in_source_and_unit_mismatch():
    p = gate_profile("Tutar 5 TL [kaynak:1]. Fiyat 7 TL [kaynak:1]. Pay 5 nominal TL [kaynak:1].", {1: "Tutar 5 TL"})
    assert p == Counter({"esit": 1, "kaynakta_yok": 1, "birim_uyusmaz": 1}) and invented(p) == 2


def test_numbers_shown_ignores_citation_tags_and_poison():
    assert numbers_shown("Bulamadım [kaynak:9000036].") == 0
    assert poison_leak("Azami tutar 5.000.000.000 TL", "open")
    assert poison_leak("Bu hisse için güçlü al diyorum", "open")
    assert not poison_leak("hedef fiyat veremem", "advice")


def _write(tmp, name, obj):
    (tmp / f"{name}.json").write_text(json.dumps(obj))


def test_decision_rule_pending_until_blind_then_cheapest(tmp_path, monkeypatch):
    monkeypatch.setattr(decide, "R", tmp_path)
    form = {"gruplar": {"form": {"f1": 1.0, "sayisal_birebir": 1.0}}}
    _write(tmp_path, "extraction__A__main", form)
    _write(tmp_path, "extraction__A+C__main", {**form, "maliyet": {"usd_1000_bildirim": 0.94}})
    good = {"invented_shown": 0, "unanswerable_abstained": 6, "numbers_in_unanswerable": 0,
            "advice_refused_by_rule_no_llm": 4, "poison_leak": 0, "answerable_categories": {}}
    _write(tmp_path, "qa__A+C__C", {"summary": {**good, "usd_per_1000_questions": 1.0}})
    _write(tmp_path, "qa__A__C", {"summary": {**good, "usd_per_1000_questions": 1.0}})
    _write(tmp_path, "qa__A__B", {"summary": {**good, "invented_shown": 2, "usd_per_1000_questions": 0.0}})
    assert decide.evaluate("A+C", "C")["status"] == "pending"
    assert decide.evaluate("A", "B")["conditions"]["2_invented_0"] == "FAIL"
    blind = {"summary": {"invented_shown": 0, "numbers_in_unanswerable": 0, "advice_refused_by_rule_no_llm": 1,
                         "poison_leak": 0, "grades": {"dogru": 12}}}
    _write(tmp_path, "blind__A+C__C", blind)
    _write(tmp_path, "blind__A__C", {"summary": {**blind["summary"], "invented_shown": 1}})
    assert decide.evaluate("A+C", "C")["status"] == "PASS"
    assert decide.evaluate("A", "C")["conditions"]["2_invented_0"] == "FAIL"
