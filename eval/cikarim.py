"""TEYİT · eval/cikarim.py — çıkarım ölçüm düzeneği                        v1 · 2026-11-24
🧪 make eval-cikarim   →  eval/results/cikarim__A__sentetik.json (metinsiz) + ekrana tablo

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

from teyit.ayristir import Olay, ayristir, sentetik_html_oku
from teyit.sayi import katla

KOK = Path(__file__).resolve().parents[1]
FORM = ("geri_alim", "kar_payi", "sermaye")


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(s) for s in p.read_text("utf-8").splitlines()]


def _esit(a: str, b: str, birim: str) -> bool:
    if birim == "metin":
        return " ".join(katla(a).split()) == " ".join(katla(b).split())
    try:
        return Decimal(a) == Decimal(b)
    except InvalidOperation:
        return a == b


def calistir(yontem: str = "A", klasor: Path = KOK / "data/sentetik") -> tuple[dict[int, list[Olay]], dict[int, str]]:
    olaylar, turler = {}, {}
    for b in _jsonl(klasor / "korpus.jsonl"):
        if yontem != "A":
            raise NotImplementedError(yontem)            # B / C / A+B / A+C: Adım 6
        tur, o = ayristir(sentetik_html_oku(b["html"]))
        olaylar[b["id"]], turler[b["id"]] = o, tur
    return olaylar, turler


def olc(tahmin: dict[int, list[Olay]], tahmin_tur: dict[int, str], klasor: Path = KOK / "data/sentetik") -> dict:
    korpus = {b["id"]: b for b in _jsonl(klasor / "korpus.jsonl")}
    etiket = {e["id"]: e for e in _jsonl(klasor / "etiketler.jsonl")}
    gruplar: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    alan_bazli: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    bayrak = defaultdict(int)
    tur_dogru = tur_toplam = 0

    for bid, e in etiket.items():
        b = korpus[bid]
        grup = "form" if b["tur"] in FORM else "oda"
        altin = {(o["alan"], o["satir"]): o for o in e["olaylar"]}
        tah = {(o.alan, o.satir): o for o in tahmin.get(bid, []) if o.konum != "bayrak"}
        for anahtar, a in altin.items():
            sayisal = a["birim"] not in ("metin",)
            for g in (grup, "toplam", f"{grup}:{a['konum']}"):
                gruplar[g]["altin"] += 1
                gruplar[g]["altin_sayisal"] += sayisal
            t = tah.get(anahtar)
            if t is None:
                sinif = "eksik"
            elif _esit(t.deger, a["deger"], a["birim"]) and t.birim == a["birim"]:
                sinif = "dogru"
            elif _esit(t.deger, a["deger"], a["birim"]):
                sinif = "birim_uyusmaz"
            else:
                sinif = "deger_yanlis"
            for g in (grup, "toplam", f"{grup}:{a['konum']}"):
                gruplar[g][sinif] += 1
                if sinif == "dogru" and sayisal:
                    gruplar[g]["dogru_sayisal"] += 1
            alan_bazli[f"{b['tur']}.{a['alan']}"][sinif] += 1
        for anahtar in set(tah) - set(altin):
            for g in (grup, "toplam"):
                gruplar[g]["fazla"] += 1
            alan_bazli[f"{b['tur']}.{anahtar[0]}"]["fazla"] += 1
        bay = {o.alan: o.deger for o in tahmin.get(bid, []) if o.konum == "bayrak"}
        for k, v in b["bayraklar"].items():
            bayrak["toplam"] += 1
            bayrak["dogru"] += bay.get(k) == ("evet" if v else "hayir")
        if b["tur"] == "oda_genel":
            tur_toplam += 1
            tur_dogru += tahmin_tur.get(bid) == e["olay_turu"]

    def f1(g: dict) -> dict:
        tp, altin = g["dogru"], g["altin"]
        tahmin_say = tp + g["birim_uyusmaz"] + g["deger_yanlis"] + g["fazla"]
        p = tp / tahmin_say if tahmin_say else 0.0
        r = tp / altin if altin else 0.0
        hata = g["birim_uyusmaz"] + g["deger_yanlis"] + g["eksik"] + g["fazla"]
        return {"p": round(p, 4), "r": round(r, 4), "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0,
                "sayisal_birebir": round(g["dogru_sayisal"] / g["altin_sayisal"], 4) if g["altin_sayisal"] else None,
                "birim_karisikligi_payi": round(g["birim_uyusmaz"] / hata, 4) if hata else 0.0,
                **{k: g[k] for k in ("altin", "dogru", "birim_uyusmaz", "deger_yanlis", "eksik", "fazla")}}

    return {"gruplar": {k: f1(v) for k, v in sorted(gruplar.items())},
            "alanlar": {k: dict(v) for k, v in sorted(alan_bazli.items())},
            "bayrak_dogruluk": round(bayrak["dogru"] / bayrak["toplam"], 4),
            "oda_olay_turu_dogruluk": round(tur_dogru / tur_toplam, 4), "oda_bildirim": tur_toplam}


def tablo_yaz(ad: str, r: dict) -> str:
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


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--yontem", default="A")
    g = p.parse_args()
    tahmin, turler = calistir(g.yontem)
    r = olc(tahmin, turler)
    cikti = KOK / f"eval/results/cikarim__{g.yontem}__sentetik.json"
    cikti.write_text(json.dumps({"yontem": g.yontem, "korpus": "sentetik", **r}, ensure_ascii=False, indent=1) + "\n")
    print(tablo_yaz(f"[{g.yontem}] sentetik", r))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
