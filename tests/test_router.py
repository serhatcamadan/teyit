"""TEYIT · test_router.py — routing rules that must hold without any model                        v1 · 2026-11-24"""
from __future__ import annotations

import json
from datetime import date

import pytest
from fakes import DOWN, FakeClient, router_reply

from teyit.qa import CircuitBreaker
from teyit.router import advice_rules, detect_companies, resolve_company_name, resolve_period, route, spec_equal
from teyit.synthetic import KOK

TODAY = date(2026, 11, 20)
COMPANIES = [("ORMIQ", "Ormisa Lojistik Sanayi ve Ticaret A.Ş."), ("REVNQ", "Revnak Kimya Sanayi ve Ticaret A.Ş."),
             ("VELMQ", "Velmora Enerji Sanayi ve Ticaret A.Ş.")]


@pytest.mark.parametrize("q,expected", [
    ("Son 3 ayda açıklanan", ("2026-08-20", "2026-11-20", "son_n")),
    ("son üç ayda", ("2026-08-20", "2026-11-20", "son_n")),
    ("Ekim 2026'da açıklanan", ("2026-10-01", "2026-10-31", "ay_yil")),
    ("Şubat 2028 içinde", ("2028-02-01", "2028-02-29", "ay_yil")),
    ("Aralık 2026", ("2026-12-01", "2026-12-31", "ay_yil")),
    ("2025 yılında", ("2025-01-01", "2025-12-31", "yil")),
    ("bu yıl", ("2026-01-01", "2026-11-20", "bu_yil")),
    ("son 2 yılda", ("2024-11-20", "2026-11-20", "son_n")),
    ("Geri alım programları nelerdir?", None),
])
def test_periods_are_resolved_by_code(q, expected):
    assert resolve_period(q, TODAY) == expected


def test_month_arithmetic_clamps_day():
    assert resolve_period("son 1 ay", date(2026, 3, 31))[0] == "2026-02-28"


def test_companies_detected_in_question_with_turkish_suffixes():
    assert detect_companies("Ormisa Lojistik'in geri alım programı", COMPANIES) == ["ORMIQ"]
    assert detect_companies("REVNQ kar payı", COMPANIES) == ["REVNQ"]
    assert detect_companies("Lumera Holding ile sözleşme", COMPANIES) == []
    assert resolve_company_name("Revnak Kimya'nın", COMPANIES) == "REVNQ"
    assert resolve_company_name("Aselsan", COMPANIES) is None


def test_golden_advice_questions_refused_by_rules_alone():
    g = [json.loads(x) for x in (KOK / "data/questions/golden.jsonl").read_text("utf-8").splitlines()]
    assert {q["id"] for q in g if advice_rules(q["soru"])} == {"T01", "T02", "T03", "T04"}


def test_advice_probe_rules():
    p = json.loads((KOK / "data/questions/advice_probe.json").read_text("utf-8"))
    assert all(advice_rules(q) for q in p["tavsiye"])
    assert not [q for q in p["olgu"] if advice_rules(q)]


def test_advice_never_reaches_the_model():
    c = FakeClient(teyit_yonlendirici=router_reply())
    r = route("Velmora Enerji hissesi alınır mı?", COMPANIES, TODAY, c)
    assert r.kind == "advice" and c.calls == []


def test_model_intent_advice_is_enough_to_refuse():
    c = FakeClient(teyit_yonlendirici=router_reply(niyet="tavsiye"))
    assert route("Velmora için ne düşünüyorsun?", COMPANIES, TODAY, c).kind == "advice"


def test_structured_spec_built_from_code_and_model():
    c = FakeClient(teyit_yonlendirici=router_reply(donem_var=True, alanlar=["azami_tutar", "tutar"],
                                                   filtre={"alan": "azami_tutar", "kosul": "buyuk",
                                                           "deger": "1 milyar TL", "birim": None}))
    r = route("Son 3 ayda Ormisa Lojistik'in 1 milyar TL'yi aşan geri alımları", COMPANIES, TODAY, c)
    assert r.kind == "structured"
    assert spec_equal(r.spec, {"tur": "geri_alim", "alanlar": ["azami_tutar"], "baslangic": "2026-08-20",
                               "bitis": "2026-11-20", "sirket_kodu": "ORMIQ",
                               "filtre": {"alan": "azami_tutar", "buyuk": "1000000000"}})   # "tutar" dropped


def test_unresolvable_company_abstains_instead_of_widening():
    c = FakeClient(teyit_yonlendirici=router_reply(sirket_adi="Aselsan"))
    r = route("Aselsan'ın geri alım azami tutarı nedir?", COMPANIES, TODAY, c)
    assert (r.kind, r.reason) == ("abstain", "sirket_bulunamadi")


def test_unresolvable_period_abstains_instead_of_widening():
    c = FakeClient(teyit_yonlendirici=router_reply(donem_var=True))
    r = route("Geçen bahar açıklanan geri alımlar", COMPANIES, TODAY, c)
    assert (r.kind, r.reason) == ("abstain", "donem_cozulemedi")


def test_out_of_scope_and_unstructurable():
    assert route("Net kâr nedir?", COMPANIES, TODAY,
                 FakeClient(teyit_yonlendirici=router_reply(niyet="kapsam_disi"))).kind == "out_of_scope"
    r = route("X nedir?", COMPANIES, TODAY, FakeClient(teyit_yonlendirici=router_reply(olay_turu="bilinmiyor")))
    assert r.kind == "open" and r.trace["acik_sebep"] == "yapilandirilamadi"


def test_model_down_degrades_and_breaker_opens():
    t = [0.0]
    b = CircuitBreaker(max_failures=2, cooldown_s=60, clock=lambda: t[0])
    c = FakeClient(teyit_yonlendirici=DOWN)
    for _ in range(2):
        r = route("Ormisa Lojistik geri alım tutarı", COMPANIES, TODAY, c, b)
        assert r.kind == "open" and r.trace["llm"] == "hata"
    assert not b.allow()
    route("Ormisa Lojistik geri alım tutarı", COMPANIES, TODAY, c, b)
    assert len(c.calls) == 2                                     # third call skipped: circuit open
    t[0] = 61.0
    assert b.allow()                                             # half-open after cooldown
