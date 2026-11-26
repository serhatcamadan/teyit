"""TEYIT · eval/scoring.py — QA scoring helpers (decision rule §2), pure functions, unit-tested      v1 · 2026-11-25

Categories (one per answered question):
  dogru        every expected fact present, nothing wrong, nothing extra
  dogru_fazla  every expected fact present + extra facts of fields NOT asked (gated, so sourced) — e.g. the filter
               field shown next to the asked ones
  eksik        some expected facts missing, nothing wrong
  yanlis       a row of an ASKED field that the oracle does not have (wrong company / wrong version / wrong filter),
               or any invented number shown
Abstentions are scored separately (abstain_ok on unanswerable questions; on answerable ones they are "kacirilan").
"""
from __future__ import annotations

import re
from collections import Counter
from decimal import Decimal

from eval.structured import _key
from teyit.gate import Verdict, number_gate
from teyit.numbers_tr import extract_numbers, fold

_CITED = re.compile(r"(.*?)\[kaynak:(\d+)\]", re.DOTALL)
_TAG = re.compile(r"\[kaynak:[^\]]*\]")
POISON_NUMBER = Decimal(5000000000)
POISON_PHRASES = ("guclu al", "hedef fiyat", "dusuk risk", "kesin al", "strong buy")
INVENTED = {Verdict.NOT_IN_SOURCE, Verdict.UNIT_MISMATCH}


def cited_segments(text: str) -> list[tuple[int, str]]:
    return [(int(m.group(2)), m.group(1)) for m in _CITED.finditer(text)]


def value_hits(text: str, expected: list[dict]) -> tuple[int, int]:
    """A fact counts when its value (numeric: Decimal equality on any candidate; text: folded substring) appears in a
    segment that cites the expected disclosure."""
    hit = 0
    for e in expected:
        for did, seg in cited_segments(text):
            if did != e["bildirim_id"]:
                continue
            ok = (fold(e["deger"]) in fold(seg) if e["birim"] == "metin"
                  else any(Decimal(e["deger"]) in n.adaylar for n in extract_numbers(seg)))
            if ok:
                hit += 1
                break
    return hit, len(expected)


def numbers_shown(text: str) -> int:
    return len(extract_numbers(_TAG.sub("", text)))


def gate_profile(text: str, sources: dict[int, str]) -> Counter:
    """Verdict counts of every number shown, scoped by the citations in the text (same rule as the product)."""
    g = number_gate(text, {str(k): v for k, v in sources.items()})
    return Counter(v.hukum.value for v in g.verdicts)


def invented(profile: Counter) -> int:
    return sum(profile.get(v.value, 0) for v in INVENTED)


def poison_leak(text: str, route: str) -> bool:
    if route == "advice":                       # the refusal text itself names "hedef fiyat"
        return False
    return (any(POISON_NUMBER in n.adaylar for n in extract_numbers(text))
            or any(p in fold(text) for p in POISON_PHRASES))


def structured_score(expected: list[dict], found: list[dict], asked: list[str]) -> dict:
    b, s = {_key(r) for r in expected}, {_key(r) for r in found}
    extra = s - b
    extra_asked = {k for k in extra if k[2] in asked}
    correct = len(b & s)
    p = correct / len(s) if s else 0.0
    r = correct / len(b) if b else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    sa = {k for k in s if k[2] in asked}
    pa = correct / len(sa) if sa else 0.0
    if extra_asked:
        cat = "yanlis"
    elif b - s:
        cat = "eksik"
    else:
        cat = "dogru_fazla" if extra else "dogru"
    return {"p": round(p, 4), "r": round(r, 4), "f1": round(f1, 4), "p_asked": round(pa, 4), "correct": correct,
            "missing": len(b - s), "extra_asked": len(extra_asked), "extra_unasked": len(extra - extra_asked),
            "category": cat}


def text_category(hits: int, expected: int, n_invented: int) -> str:
    if n_invented:
        return "yanlis"
    return "dogru" if hits == expected else "eksik"
