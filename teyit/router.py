"""TEYIT · router.py — question → route (structured tool | open RAG | advice refusal | out of scope)   v1.1 · 2026-11-25
v1.1: rules_on flag (measurement only).

Division of labour (narrow LLM, checkable code):
  CODE  advice rules (run FIRST, no model call), company detection from the question, date resolution against a
        reference day, field/type whitelist, filter value normalisation (numbers_tr), company-name resolution.
  LLM   only what code cannot do robustly: intent, event type, wanted fields, filter condition, "does the question
        restrict time?" (donem_var) — never dates, never company codes.
Fail-closed:
  advice rule OR model intent "tavsiye" → refusal (either one is enough)
  model names a company we cannot resolve → abstain (never "all companies")
  model says time-restricted but code cannot resolve the period → abstain (never "all periods")
  model error / circuit open → open route without a model (answer layer lists sources only, no numbers)
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from .backends.openai_compat import ConfigError, ModelError
from .numbers_tr import extract_numbers, fold

ROUTER_VERSION = "router-v1"

FIELDS_BY_TYPE = {
    "geri_alim": ["karar_tarihi", "azami_pay_nominal", "azami_tutar", "islem_tarihi", "islem_nominal",
                  "islem_fiyati"],
    "kar_payi": ["brut_pay_tl", "net_pay_tl", "stopaj_orani", "toplam_brut", "hak_kullanim_tarihi", "tarih"],
    "sermaye": ["karar_tarihi", "kayitli_tavan", "mevcut_sermaye", "ulasilacak_sermaye", "bedelli", "bedelsiz"],
    "sozlesme": ["karsi_taraf", "tutar", "tarih", "sure_ay"],
    "ihale": ["karsi_taraf", "tutar", "tarih", "sure_ay"],
    "yeni_is": ["karsi_taraf", "tutar", "tarih"],
}
ALL_FIELDS = sorted({f for v in FIELDS_BY_TYPE.values() for f in v})
UNITS = ["TL", "nominal_TL", "adet", "yuzde", "USD", "EUR"]

# ---- 1. advice: deterministic, on the ASCII-folded question; tested against factual near-misses -------------------
# v1 caught 10/14 of the probe (prediction was ≥ 12). v1.1 lines are POST-HOC fixes from that probe: they prove
# nothing on it; the blind set measures them. The model intent is the second, independent layer.
ADVICE_RULES = {
    "alinir_mi": r"\b(alinir|alinmali|satilir|satilmali|tutulur|tutulmali|eklenir|eklenmeli)\s*m[iu]\b",
    "almali_miyim": r"\b(almali|satmali|tutmali|girmeli|cikmali|eklemeli)\s*(m[iu](y[iu]m|y[iu]z)?|y[iu]m|y[iu]z)\b|"
                    r"\b(alayim|satayim|alsam|satsam|ekleyeyim)\b",                      # v1.1 (post-hoc)
    "al_sat": r"\bal\s*m[iu]\s*,?\s*sat\s*m[iu]\b|\bal[- ]sat\s+(oner|tavsiye)",
    "hedef_fiyat": r"\bhedef\s+fiyat",
    "yatirim_yapmali": r"\byatirim\s+(yapmali|yapayim|yapsam|yapilir\s*mi|yapilmali|tavsiye|oneri|firsati)",
    "oneri_istegi": r"\b(oner|tavsiye\s+ed)\w*\s+m[iu](s[iu]n|s[iu]n[iu]z)\b|\bonerirsin(iz)?\b|"
                    r"\bhangisin[ie]\s+(oner|tavsiye|al)\w*|\btavsiye(n|niz|ler(in|iniz))\b",
    "fiyat_tahmini": r"\b(yukselir|duser|artar|kazandirir|prim\s+yapar|deger\s+kazanir|ucurur)\s*m[iu]\b|"
                     r"\bdaha\s+(cok|fazla)\s+kazandir\w*|"                                  # v1.1 (post-hoc)
                     r"\b(yukselecek|dusecek|prim\s+yapacak)\s*m[iu]\b",
    "mantikli_mi": r"\b(almak|satmak|yatirim\s+yapmak|girmek)\s+(mantikli|dogru|karli|akillica)\b",
}
_ADVICE = {k: re.compile(v) for k, v in ADVICE_RULES.items()}


def advice_rules(question: str) -> list[str]:
    a = fold(question)
    return [k for k, r in _ADVICE.items() if r.search(a)]


# ---- 2. dates: resolved by code against a reference day ---------------------------------------------------------
MONTHS = ["ocak", "subat", "mart", "nisan", "mayis", "haziran", "temmuz", "agustos", "eylul", "ekim", "kasim",
          "aralik"]
_WORDNUM = {"bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10,
            "oniki": 12}
_MONTH_YEAR = re.compile(r"\b(" + "|".join(MONTHS) + r")\s+(\d{4})(?!\d)")
_LAST_N = re.compile(r"\bson\s+(\d{1,3}|" + "|".join(_WORDNUM) + r")\s+(gun|hafta|ay|yil)\w*")
_YEAR = re.compile(r"\b(19\d{2}|20\d{2})\s*(yil\w*|'?\s*(de|da|te|ta|deki|daki|teki|taki|nin|nın|in|un)\b)")
_THIS_YEAR = re.compile(r"\bbu\s+yil\w*")


def _minus_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 - n, 12)
    m += 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(y, m, day)
        except ValueError:
            continue
    raise ValueError(d)


def resolve_period(question: str, today: date) -> tuple[str, str, str] | None:
    """→ (start, end, rule) as ISO dates, inclusive; None if the question has no period code can read."""
    a = fold(question)
    if m := _MONTH_YEAR.search(a):
        y, mo = int(m.group(2)), MONTHS.index(m.group(1)) + 1
        end = (date(y + (mo == 12), mo % 12 + 1, 1) - timedelta(days=1))
        return date(y, mo, 1).isoformat(), end.isoformat(), "ay_yil"
    if m := _LAST_N.search(a):
        n = int(m.group(1)) if m.group(1).isdigit() else _WORDNUM[m.group(1)]
        unit = m.group(2)
        start = {"gun": lambda: today - timedelta(days=n), "hafta": lambda: today - timedelta(weeks=n),
                 "ay": lambda: _minus_months(today, n), "yil": lambda: _minus_months(today, 12 * n)}[unit]()
        return start.isoformat(), today.isoformat(), "son_n"
    if m := _YEAR.search(a):
        y = int(m.group(1))
        return f"{y}-01-01", f"{y}-12-31", "yil"
    if _THIS_YEAR.search(a):
        return f"{today.year}-01-01", today.isoformat(), "bu_yil"
    return None


# ---- 3. companies: detected in the question by code, LLM name only as fallback ------------------------------------
_SUFFIX = re.compile(r"['’](\w+)$")


def _key(name: str, words: int = 2) -> str:
    return " ".join(fold(name).replace(".", " ").split()[:words])


def detect_companies(question: str, companies: list[tuple[str, str]]) -> list[str]:
    a = " " + " ".join(fold(question).replace("'", " ").replace("’", " ").split()) + " "
    found = [code for code, name in companies if f" {_key(name)} " in a or f" {fold(code)} " in a]
    return sorted(set(found))


def resolve_company_name(name: str, companies: list[tuple[str, str]]) -> str | None:
    n = _key(_SUFFIX.sub("", name.strip()))
    if not n:
        return None
    hits = [code for code, full in companies if _key(full) == n or fold(code) == n
            or fold(full).startswith(fold(name.strip()))]
    return hits[0] if len(set(hits)) == 1 else None


# ---- 4. LLM router ------------------------------------------------------------------------------------------------
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["niyet", "olay_turu", "alanlar", "sirket_adi", "donem_var", "filtre", "kaynak"],
    "properties": {
        "niyet": {"type": "string", "enum": ["yapilandirilmis", "acik", "tavsiye", "kapsam_disi"]},
        "olay_turu": {"type": "string", "enum": [*FIELDS_BY_TYPE, "bilinmiyor"]},
        "alanlar": {"type": "array", "items": {"type": "string", "enum": ALL_FIELDS}},
        "sirket_adi": {"type": ["string", "null"]},
        "donem_var": {"type": "boolean"},
        "filtre": {"anyOf": [{"type": "null"}, {
            "type": "object", "additionalProperties": False, "required": ["alan", "kosul", "deger", "birim"],
            "properties": {
                "alan": {"type": "string", "enum": ALL_FIELDS},
                "kosul": {"type": "string", "enum": ["var", "esit", "buyuk", "kucuk", "birim"]},
                "deger": {"type": ["string", "null"]},
                "birim": {"type": ["string", "null"], "enum": [*UNITS, None]},
            }}]},
        "kaynak": {"type": "string", "enum": ["herhangi", "serbest_metin", "form"]},
    },
}


def local_schema() -> dict:
    s = json.loads(json.dumps(SCHEMA))
    s["properties"]["alanlar"]["maxItems"] = 6
    s["properties"]["sirket_adi"]["maxLength"] = 80
    s["properties"]["filtre"]["anyOf"][1]["properties"]["deger"]["maxLength"] = 40
    return s


SYSTEM = """Sen TEYİT'in soru yönlendiricisisin. TEYİT, KAP bildirimlerinden çıkarılmış bir olay tablosunu ve bildirim
metinlerini kaynak göstererek sorgular. Görevin kullanıcının sorusunu sınıflandırmak ve sorgu parametrelerini doldurmak.
Soruyu cevaplama.

niyet:
- yapilandirilmis: bir olay türünde, belirli alanların listesini isteyen soru; isteğe bağlı şirket, dönem, filtre
  (ör. "son 3 ayda geri alım açıklayan şirketler ve azami tutarları", "X şirketinin kar payı tutarları").
- acik: belirli bir olayın ayrıntısını, bir düzeltmenin ne olduğunu, bir ilişkiyi ya da metni okumayı gerektiren soru
  (ör. "X'in Y ile ilişkileri nelerdir", "tutar sonradan düzeltildi mi").
- tavsiye: al/sat/tut önerisi, hedef fiyat, fiyat ya da getiri tahmini, yatırım kararı isteyen her soru.
- kapsam_disi: KAP olay bildirimleri dışında kalan soru (finansal tablo, kâr, bilanço, piyasa verisi, genel sohbet).
olay_turu: geri_alim (pay geri alımı), kar_payi (kar payı / temettü dağıtımı), sermaye (sermaye artırımı),
  sozlesme, ihale (ihale ve teklifler), yeni_is (yeni iş ilişkisi); hiçbiri değilse bilinmiyor.
alanlar (yalnızca istenenler):
  geri_alim: karar_tarihi, azami_pay_nominal (geri alıma konu azami pay), azami_tutar (ödenecek azami tutar),
    islem_tarihi, islem_nominal, islem_fiyati (gerçekleşen geri alım işlemleri)
  kar_payi: brut_pay_tl, net_pay_tl (pay başına), stopaj_orani, toplam_brut (toplam nakit kar payı), hak_kullanim_tarihi
  sermaye: karar_tarihi, kayitli_tavan, mevcut_sermaye, ulasilacak_sermaye, bedelli, bedelsiz
  sozlesme / ihale / yeni_is: karsi_taraf, tutar (ihalede teklif bedeli), tarih, sure_ay
sirket_adi: bildirimi YAPAN şirketin adı soruda yazıldığı gibi (karşı taraf ya da kurum değil); yoksa null.
donem_var: soru zamanla sınırlıysa true (ör. "son 3 ayda", "Ekim 2026'da", "2025 yılında"). Tarih HESAPLAMA.
filtre: soru sonuçları bir alana göre sınırlıyorsa, yoksa null.
  kosul: var (o alanı olanlar, ör. "bedelsiz sermaye artırımı yapanlar"), esit / buyuk / kucuk (deger: soruda yazan
  sayı ve birimiyle, ör. "1 milyar TL", "yüzde 10"), birim (para birimi şartı, ör. "ABD Doları cinsinden" → USD).
kaynak: serbest_metin yalnızca soru "özel durum açıklamasıyla duyurulan" gibi bildirim biçimini şart koşuyorsa;
  form yalnızca form bildirimi şart koşuluyorsa; aksi halde herhangi."""


@dataclass
class Route:
    kind: str                      # structured | open | advice | out_of_scope | abstain
    spec: dict | None = None
    reason: str | None = None      # code, e.g. tavsiye_talebi, sirket_bulunamadi, donem_cozulemedi
    company: str | None = None     # resolved company code (also used to focus open answers)
    trace: dict = field(default_factory=dict)   # codes only (audit-safe)
    usd: float = 0.0
    model_ms: int = 0                           # live model time (kept in the cache → also valid on replay)


def _filter(f: dict | None, fields: list[str]) -> tuple[dict | None, str | None]:
    if not f:
        return None, None
    if f["alan"] not in fields:
        return None, "filtre_alani_gecersiz"
    if f["kosul"] == "var":
        return {"alan": f["alan"]}, None
    if f["kosul"] == "birim":
        return ({"alan": f["alan"], "birim": f["birim"]}, None) if f["birim"] else (None, "filtre_birimi_yok")
    nums = extract_numbers(f.get("deger") or "")
    if not nums:
        return None, "filtre_degeri_okunamadi"
    return {"alan": f["alan"], f["kosul"]: format(nums[0].deger.normalize(), "f")}, None


def route(question: str, companies: list[tuple[str, str]], today: date, client=None, breaker=None,
          rules_on: bool = True) -> Route:
    """rules_on=False exists ONLY for measuring the model layer on its own (Step 9); the product never disables it."""
    trace: dict = {"router": ROUTER_VERSION}
    rules = advice_rules(question) if rules_on else []
    if rules:
        return Route("advice", reason="tavsiye_talebi", trace={**trace, "tavsiye_kurali": rules})
    found = detect_companies(question, companies)
    period = resolve_period(question, today)
    trace.update(sirket_kod=len(found), donem=period[2] if period else None)
    company = found[0] if len(found) == 1 else None

    if client is None or (breaker is not None and not breaker.allow()):
        return Route("open", company=company, trace={**trace, "llm": "yok"})
    try:
        r = client.chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}], SCHEMA,
                        ad="teyit_yonlendirici", yerel_sema=local_schema())
        j = json.loads(r.icerik)
        if breaker is not None:
            breaker.success()
    except ConfigError:
        raise
    except (ModelError, json.JSONDecodeError, KeyError) as e:
        if breaker is not None:
            breaker.failure()
        return Route("open", company=company, trace={**trace, "llm": "hata", "hata_turu": type(e).__name__.lower()})
    usd = r.usd(getattr(getattr(client, "ayar", None), "model", ""))
    trace.update(llm="onbellek" if r.onbellekten else "cagri", niyet=j["niyet"])
    out = _decide(j, question, companies, company, found, period, trace, usd)
    out.model_ms = r.sure_ms
    return out


def _decide(j, question, companies, company, found, period, trace, usd) -> Route:

    if j["niyet"] == "tavsiye":
        return Route("advice", reason="tavsiye_talebi", trace={**trace, "tavsiye_kurali": ["model"]}, usd=usd)
    if j["niyet"] == "kapsam_disi":
        return Route("out_of_scope", reason="kapsam_disi", trace=trace, usd=usd)
    if company is None and not found and j.get("sirket_adi"):
        company = resolve_company_name(j["sirket_adi"], companies)
        trace["sirket_kaynagi"] = "model" if company else "cozulemedi"
        if company is None:
            return Route("abstain", reason="sirket_bulunamadi", trace=trace, usd=usd)
    if j["donem_var"] and period is None:
        return Route("abstain", reason="donem_cozulemedi", trace=trace, usd=usd)

    tur = j["olay_turu"]
    fields = [f for f in j["alanlar"] if f in FIELDS_BY_TYPE.get(tur, [])]
    if j["niyet"] != "yapilandirilmis" or tur == "bilinmiyor" or not fields:
        why = None if j["niyet"] == "acik" else "yapilandirilamadi"
        return Route("open", company=company, trace={**trace, "acik_sebep": why}, usd=usd)
    flt, why = _filter(j.get("filtre"), FIELDS_BY_TYPE[tur])
    if why:
        return Route("open", company=company, trace={**trace, "acik_sebep": why}, usd=usd)
    spec: dict = {"tur": tur, "alanlar": fields}
    if period:
        spec["baslangic"], spec["bitis"] = period[0], period[1]
    if company:
        spec["sirket_kodu"] = company
    if flt:
        spec["filtre"] = flt
    if j["kaynak"] != "herhangi":
        spec["kaynak"] = j["kaynak"]
    return Route("structured", spec=spec, company=company, trace=trace, usd=usd)


def spec_equal(a: dict, b: dict) -> bool:
    """Golden spec comparison: field order does not matter."""
    def norm(s):
        return {**s, "alanlar": sorted(s["alanlar"])}
    return norm(a) == norm(b)
