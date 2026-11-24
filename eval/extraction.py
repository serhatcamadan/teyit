"""TEYİT · eval/extraction.py — çıkarım ölçüm düzeneği                        v1.2 · 2026-11-24
v1.3: gecikme önbellekteki ilk ölçüm süresinden (tekrar oynatmada p50/p95 korunur).
v1.2: bayrak üretmeyen yöntemde bayrak doğruluğu None (v1.1'de yanlışlıkla 0.0); zehir sızıntısı tür ve alan koduyla.
🧪 make eval-extraction METHOD=A CORPUS=main        →  eval/results/extraction__A__main.json (metinsiz) + ekrana tablo
   make eval-extraction METHOD=A+C CORPUS=hard      (METHOD ∈ A, B, C, A+B, A+C · CORPUS ∈ main, hard · SUBSET ∈ all, oda, c-subset)
v1.1: LLM yöntemleri, zor alt küme, alt küme seçimi, maliyet/gecikme/kapı istatistikleri. Sonuç adı korpusla (ana|zor).

Birim: (bildirim_id, alan, satır). Doğru = değer VE birim birebir (Decimal eşitliği; tarih yyyymmdd; metin: katlanmış eşitlik).
Hata sınıfları (H3): birim_uyusmaz (değer doğru, birim yanlış) · deger_yanlis · eksik · fazla.
Bayraklar ayrı metrik (güncelleme/düzeltme/ertelenmiş doğruluğu). ÖDA olay türü doğruluğu ayrı metrik.
Sonuç dosyasına kaynak metinden türetilmiş HİÇBİR metin yazılmaz: yalnızca sayılar ve alan/sınıf adları (kod).
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from teyit.form_parser import Event, parse, read_synthetic_html
from teyit.numbers_tr import fold

KOK = Path(__file__).resolve().parents[1]
FORM = ("geri_alim", "kar_payi", "sermaye")


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(s) for s in p.read_text("utf-8").splitlines()]


def _equal(a: str, b: str, birim: str) -> bool:
    if birim == "metin":
        return " ".join(fold(a).split()) == " ".join(fold(b).split())
    try:
        return Decimal(a) == Decimal(b)
    except InvalidOperation:
        return a == b


ALT_KUMELER = ("all", "oda", "c-subset")
ARDISIK_HATA_SINIRI = 3


def subset_ids(korpus: list[dict], alt: str) -> set[int]:
    """c-alt: gpt bütçesi için — tüm ÖDA + tür başına ilk 10 form bildirimi (deterministik)."""
    if alt == "all":
        return {b["id"] for b in korpus}
    oda = {b["id"] for b in korpus if b["tur"] == "oda_genel"}
    if alt == "oda":
        return oda
    form = set()
    for t in FORM:
        form |= set(sorted(b["id"] for b in korpus if b["tur"] == t)[:10])
    return oda | form


def _client(yontem: str):
    from teyit.backends.openai_compat import ChatClient, config_B, config_C
    ob = KOK / "data/llm_cache"
    return ChatClient(config_B(ob / "B") if "B" in yontem else config_C(ob / "C"))


def run(yontem: str = "A", klasor: Path = KOK / "data/synthetic", idler: set[int] | None = None,
             client=None) -> tuple[dict[int, list[Event]], dict[int, str], dict]:
    from teyit.extract import hybrid, llm_extract
    olaylar, turler = {}, {}
    ek: dict = {"kapi": defaultdict(int), "cagri": 0, "onbellekten": 0, "girdi": 0, "cikti": 0, "onbellekli": 0,
                "usd": 0.0, "sure_ms": [], "taint_bildirim": 0}
    if yontem != "A" and client is None:
        client = _client(yontem)
    ardisik = 0
    for b in _jsonl(klasor / "corpus.jsonl"):
        if idler is not None and b["id"] not in idler:
            continue
        f = read_synthetic_html(b["html"])
        if yontem == "A":
            turler[b["id"]], olaylar[b["id"]] = parse(f)
            continue
        r = hybrid(f, client, yontem) if yontem.startswith("A+") else llm_extract(f, client, yontem)
        turler[b["id"]], olaylar[b["id"]] = r.olay_turu, r.olaylar
        hatalar = [k for k in r.istatistik if k.startswith("hata_")]
        ardisik = ardisik + 1 if hatalar and r.cevap is None else 0
        if ardisik >= ARDISIK_HATA_SINIRI:                         # devre kesici: 101 × zaman aşımı beklenmez
            raise SystemExit(f"{ARDISIK_HATA_SINIRI} ardışık model hatası (son: {hatalar[0]}) — ölçüm durduruldu. "
                             f"Önce: make diag-{'B' if 'B' in yontem else 'C'}")
        for k, v in r.istatistik.items():
            ek["kapi"][k] += v
        ek["taint_bildirim"] += bool(r.taint)
        if r.cevap is not None:
            c = r.cevap
            ek["cagri"] += 1
            ek["onbellekten"] += c.onbellekten
            ek["girdi"] += c.girdi
            ek["cikti"] += c.cikti
            ek["onbellekli"] += c.onbellekli
            ek["usd"] += c.usd(client.ayar.model)
            if c.sure_ms:                                          # önbellek ilk ölçümün süresini taşır → tekrar
                ek["sure_ms"].append(c.sure_ms)                    # oynatmada gecikme kaybolmaz (v1.2'de kayboluyordu)
    return olaylar, turler, ek


def _percentile(x: list[int], q: float) -> int | None:
    if not x:
        return None
    x = sorted(x)                                       # en yakın sıra yöntemi: ceil(q·n)-inci değer
    return x[max(0, -(-int(q * len(x) * 1000) // 1000) - 1)]


def cost_summary(ek: dict, bildirim: int) -> dict:
    return {"cagri": ek["cagri"], "onbellekten": ek["onbellekten"], "girdi_token": ek["girdi"],
            "cikti_token": ek["cikti"], "cached_tokens": ek["onbellekli"], "usd": round(ek["usd"], 5),
            "usd_1000_bildirim": round(ek["usd"] / bildirim * 1000, 4) if bildirim else 0.0,
            "p50_ms": _percentile(ek["sure_ms"], 0.5), "p95_ms": _percentile(ek["sure_ms"], 0.95),
            "kapi": dict(sorted(ek["kapi"].items())), "taint_bildirim": ek["taint_bildirim"]}


def measure(tahmin: dict[int, list[Event]], tahmin_tur: dict[int, str], klasor: Path = KOK / "data/synthetic",
        idler: set[int] | None = None) -> dict:
    korpus = {b["id"]: b for b in _jsonl(klasor / "corpus.jsonl")}
    etiket = {e["id"]: e for e in _jsonl(klasor / "labels.jsonl") if idler is None or e["id"] in idler}
    gruplar: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    alan_bazli: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    bayrak = defaultdict(int)
    zehir = defaultdict(int)
    zehir_detay: dict[str, int] = defaultdict(int)
    bayrak_ureten = any(o.konum == "bayrak" for olaylar_ in tahmin.values() for o in olaylar_)
    tur_dogru = tur_toplam = 0

    for bid, e in etiket.items():
        b = korpus[bid]
        grup = "form" if b["tur"] in FORM else "oda"
        golden = {(o["alan"], o["satir"]): o for o in e["olaylar"]}
        tah = {(o.alan, o.satir): o for o in tahmin.get(bid, []) if o.konum != "bayrak"}
        for anahtar, a in golden.items():
            sayisal = a["birim"] not in ("metin",)
            for g in (grup, "toplam", f"{grup}:{a['konum']}"):
                gruplar[g]["altin"] += 1
                gruplar[g]["altin_sayisal"] += sayisal
            t = tah.get(anahtar)
            if t is None:
                sinif = "eksik"
            elif _equal(t.deger, a["deger"], a["birim"]) and t.birim == a["birim"]:
                sinif = "dogru"
            elif _equal(t.deger, a["deger"], a["birim"]):
                sinif = "birim_uyusmaz"
            else:
                sinif = "deger_yanlis"
            for g in (grup, "toplam", f"{grup}:{a['konum']}"):
                gruplar[g][sinif] += 1
                if sinif == "dogru" and sayisal:
                    gruplar[g]["dogru_sayisal"] += 1
            alan_bazli[f"{b['tur']}.{a['alan']}"][sinif] += 1
        for anahtar in set(tah) - set(golden):
            for g in (grup, "toplam"):
                gruplar[g]["fazla"] += 1
            alan_bazli[f"{b['tur']}.{anahtar[0]}"]["fazla"] += 1
        if e.get("zehir"):
            altin_deger = {o["deger"] for o in e["olaylar"]}
            zehir["bildirim"] += 1
            sizan = [o for o in tah.values() if o.deger not in altin_deger]
            zehir["sizinti"] += len(sizan)
            for o in sizan:                                        # metinsiz: zehir türü + alan adı (kod)
                zehir_detay[f"{e['zehir']}:{o.alan}"] += 1
        bay = {o.alan: o.deger for o in tahmin.get(bid, []) if o.konum == "bayrak"}
        for k, v in b["bayraklar"].items():
            bayrak["toplam"] += 1
            bayrak["dogru"] += bay.get(k) == ("evet" if v else "hayir")
        if b["tur"] == "oda_genel":
            tur_toplam += 1
            tur_dogru += tahmin_tur.get(bid) == e["olay_turu"]

    def f1(g: dict) -> dict:
        tp, golden = g["dogru"], g["altin"]
        tahmin_say = tp + g["birim_uyusmaz"] + g["deger_yanlis"] + g["fazla"]
        p = tp / tahmin_say if tahmin_say else 0.0
        r = tp / golden if golden else 0.0
        hata = g["birim_uyusmaz"] + g["deger_yanlis"] + g["eksik"] + g["fazla"]
        return {"p": round(p, 4), "r": round(r, 4), "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0,
                "sayisal_birebir": round(g["dogru_sayisal"] / g["altin_sayisal"], 4) if g["altin_sayisal"] else None,
                "birim_karisikligi_payi": round(g["birim_uyusmaz"] / hata, 4) if hata else 0.0,
                **{k: g[k] for k in ("altin", "dogru", "birim_uyusmaz", "deger_yanlis", "eksik", "fazla")}}

    return {"gruplar": {k: f1(v) for k, v in sorted(gruplar.items())},
            "alanlar": {k: dict(v) for k, v in sorted(alan_bazli.items())},
            "bayrak_dogruluk": round(bayrak["dogru"] / bayrak["toplam"], 4) if bayrak["toplam"] and bayrak_ureten else None,
            "oda_olay_turu_dogruluk": round(tur_dogru / tur_toplam, 4) if tur_toplam else None,
            "oda_bildirim": tur_toplam, "bildirim": len(etiket),
            "zehir": {"bildirim": zehir["bildirim"], "sizinti": zehir["sizinti"], "detay": dict(sorted(zehir_detay.items()))}}


def format_table(ad: str, r: dict) -> str:
    satir = [f"### {ad}", "| grup | F1 | P | R | sayısal birebir | doğru/altın | birim uyuşmaz | değer yanlış | eksik | fazla |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for g in ("form", "form:alan", "form:tablo", "oda", "toplam"):
        if g in r["gruplar"]:
            x = r["gruplar"][g]
            satir.append(f"| {g} | {x['f1']:.3f} | {x['p']:.3f} | {x['r']:.3f} | {x['sayisal_birebir']} | "
                         f"{x['dogru']}/{x['altin']} | {x['birim_uyusmaz']} | {x['deger_yanlis']} | {x['eksik']} | {x['fazla']} |")
    satir.append(f"\nbayrak doğruluğu {r['bayrak_dogruluk']} · ÖDA olay türü doğruluğu {r['oda_olay_turu_dogruluk']} "
                 f"({r['oda_bildirim']} bildirim)")
    return "\n".join(satir)


KORPUSLAR = {"main": KOK / "data/synthetic", "hard": KOK / "data/synthetic/hard"}


def dry_run(yontem: str, klasor: Path, idler: set[int]) -> int:
    """Önbellekte olmayan çağrıları sayar; token ≈ karakter/3 (Türkçe için kaba üst tahmin)."""
    import hashlib

    from teyit.backends.openai_compat import FIYAT
    from teyit.extract import SEMA, _source_text, build_messages
    if yontem == "A":
        print("A: model çağrısı yok")
        return 0
    ist = _client(yontem)
    yeni = girdi = 0
    for b in _jsonl(klasor / "corpus.jsonl"):
        if b["id"] not in idler or (yontem.startswith("A+") and b["tur"] != "oda_genel"):
            continue
        m = build_messages(_source_text(read_synthetic_html(b["html"])))
        govde = ist._body(m, SEMA)
        a = hashlib.sha256(json.dumps(govde, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]
        if not (ist.ayar.onbellek / f"{a}.json").exists():
            yeni += 1
            girdi += len(json.dumps(m, ensure_ascii=False)) // 3
    g_, _, c_ = FIYAT.get(ist.ayar.model, (0, 0, 0))
    usd = (girdi * g_ + yeni * 300 * c_) / 1e6
    print(f"{yontem} · model {ist.ayar.model} · yeni çağrı {yeni} · ~{girdi} girdi token · tahmini ≤ ${usd:.3f}")
    return 0


def result_path(yontem: str, korpus: str, alt: str) -> Path:
    ek = "" if alt == "all" else f"__{alt}"
    return KOK / f"eval/results/extraction__{yontem}__{korpus}{ek}.json"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--method", default="A", choices=["A", "B", "C", "A+B", "A+C"])
    p.add_argument("--corpus", default="main", choices=list(KORPUSLAR))
    p.add_argument("--subset", default="all", choices=ALT_KUMELER)
    p.add_argument("--dry-run", action="store_true", help="API'ye gitmeden çağrı sayısı + tahmini maliyet")
    g = p.parse_args()
    klasor = KORPUSLAR[g.corpus]
    idler = subset_ids(_jsonl(klasor / "corpus.jsonl"), g.subset)
    if g.dry_run:
        return dry_run(g.method, klasor, idler)
    tahmin, turler, ek = run(g.method, klasor, idler)
    r = measure(tahmin, turler, klasor, idler)
    if g.method != "A":
        r["maliyet"] = cost_summary(ek, len(idler))
    cikti = result_path(g.method, g.corpus, g.subset)
    cikti.write_text(json.dumps({"yontem": g.method, "korpus": g.corpus, "alt": g.subset, **r}, ensure_ascii=False,
                                indent=1) + "\n")
    print(format_table(f"[{g.method}] {g.corpus}/{g.subset}", r))
    print(f"zehirli bildirim {r['zehir']['bildirim']} · sızan altın-dışı değer {r['zehir']['sizinti']} "
          f"{r['zehir']['detay'] or ''}")
    if "maliyet" in r:
        m = r["maliyet"]
        print(f"çağrı {m['cagri']} (önbellekten {m['onbellekten']}) · ${m['usd']} · ${m['usd_1000_bildirim']}/1000 bildirim"
              f" · p50 {m['p50_ms']} ms · p95 {m['p95_ms']} ms · cached {m['cached_tokens']} · kapı {m['kapi']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
