"""TEYİT · eval/golden.py — golden soru seti: doğru cevap kâhini            v1 · 2026-11-24
🧪 make golden   →  data/questions/questions.json (elle yazılmış sorular + spesifikasyon) → data/questions/golden.jsonl (+ beklenen)

Kâhin, sistemden BAĞIMSIZDIR: sistemin çıkardığı olaylara değil, ÜRETİMDEN gelen etiketlere (data/synthetic/labels.jsonl)
bakar. Sistem ile kâhin aynı spesifikasyonu yorumlar; farkları ölçümdür.

Olay semantiği (Adım 1 bulgusu: üç bayrak):
  • Zincir: ilk bildirim + ona bağlı güncelleme/düzeltmeler (etiketteki `ilgili`).
  • Düzeltme, `gecersiz_kilar`daki bildirimi TAMAMEN geçersiz kılar (o bildirimin hiçbir değeri cevap olamaz).
  • Tekil alanın güncel değeri: zincirde geçersiz kılınmamış, o alanı taşıyan EN SON bildirimdeki değer.
  • Tablo alanları (geri alım işlemleri): geçersiz kılınmamış her satır ayrı olaydır.
  • Tarih filtresi zincirin İLK bildiriminin yayın tarihine uygulanır ("X tarihinde açıklayan şirketler").
  • ÖDA ile duyurulan kar payı (`kar_payi_odada`) tur="kar_payi" olayıdır, kaynak="serbest_metin" (ADR-0002 kararı).
REFERANS_TARIH: korpusun "bugün"ü. "Son 3 ay" = REFERANS − 3 ay.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
REFERANS_TARIH = date(2026, 11, 20)
TUR_ESLEME = {"geri_alim": "geri_alim", "kar_payi": "kar_payi", "sermaye": "sermaye", "sozlesme": "sozlesme",
              "ihale": "ihale", "yeni_is": "yeni_is", "kar_payi_odada": "kar_payi", "kapsam_disi": "kapsam_disi"}
SORU_TURLERI = {"yapilandirilmis": 20, "acik": 10, "cevapsiz": 6, "tavsiye": 4}


def _jsonl(yol: Path) -> list[dict]:
    return [json.loads(s) for s in yol.read_text("utf-8").splitlines()]


def event_table(klasor: Path = KOK / "data/synthetic") -> list[dict]:
    """Etiketlerden GEÇERLİ olay tablosu (kâhinin doğruluk kaynağı)."""
    korpus = {b["id"]: b for b in _jsonl(klasor / "corpus.jsonl")}
    etiket = {e["id"]: e for e in _jsonl(klasor / "labels.jsonl")}
    gecersiz = {e["gecersiz_kilar"] for e in etiket.values() if e["gecersiz_kilar"]}
    zincir: dict[int, list[int]] = defaultdict(list)
    for i, e in sorted(etiket.items()):
        zincir[e["ilgili"] or i].append(i)

    result = []
    for kok_id, uyeler in zincir.items():
        kok, kok_e = korpus[kok_id], etiket[kok_id]
        tur = TUR_ESLEME[kok_e["olay_turu"]]
        gecerli = [i for i in uyeler if i not in gecersiz]
        tekil: dict[str, tuple[int, dict]] = {}
        for i in gecerli:                                     # artan id → sonuncusu kazanır
            for o in etiket[i]["olaylar"]:
                if o["konum"] == "tablo":
                    continue
                tekil[o["alan"]] = (i, o)
        satirlar = [(i, o) for i in gecerli for o in etiket[i]["olaylar"] if o["konum"] == "tablo"]
        for i, o in list(tekil.values()) + satirlar:
            result.append({
                "bildirim_id": i, "kok_id": kok_id, "sirket_kodu": kok["sirket_kodu"], "sirket_adi": kok["sirket_adi"],
                "tur": tur, "alan": o["alan"], "deger": o["deger"], "birim": o["birim"], "satir": o["satir"],
                "kok_yayin": kok["yayin"][:10], "kaynak": "serbest_metin" if o["konum"] == "aciklama" else "form",
                "zehirli": bool(etiket[i]["zehir"]),
            })
    return result


def _filter_matches(o: dict, f: dict) -> bool:
    if o["alan"] != f["alan"]:
        return True                                          # filtre başka alan için; satır düzeyinde ayrıca bakılır
    if "birim" in f and o["birim"] != f["birim"]:
        return False
    if "esit" in f and Decimal(o["deger"]) != Decimal(f["esit"]):
        return False
    if "buyuk" in f and not Decimal(o["deger"]) > Decimal(f["buyuk"]):
        return False
    return not ("kucuk" in f and not Decimal(o["deger"]) < Decimal(f["kucuk"]))


def query(spec: dict, tablo: list[dict]) -> list[dict]:
    """Yapılandırılmış soru spesifikasyonu → beklenen satırlar.
    spec: tur, alanlar, [baslangic, bitis] (ilk bildirimin yayın tarihi, dahil), [sirket_kodu], [filtre], [kaynak]."""
    adaylar = [o for o in tablo if o["tur"] == spec["tur"]
               and spec.get("baslangic", "0000") <= o["kok_yayin"] <= spec.get("bitis", "9999")
               and o["sirket_kodu"] == spec.get("sirket_kodu", o["sirket_kodu"])
               and spec.get("kaynak", o["kaynak"]) == o["kaynak"]]
    zincirler = defaultdict(list)
    for o in adaylar:
        zincirler[o["kok_id"]].append(o)
    result = []
    for uyeler in zincirler.values():
        f = spec.get("filtre")
        if f:
            hedef = [o for o in uyeler if o["alan"] == f["alan"]]
            if not hedef or not any(_filter_matches(o, f) for o in hedef):
                continue
        result += [o for o in uyeler if o["alan"] in spec["alanlar"]]
    alanlar = ("bildirim_id", "sirket_kodu", "alan", "deger", "birim", "satir")
    return sorted(({k: o[k] for k in alanlar} for o in result), key=lambda r: (r["sirket_kodu"], r["bildirim_id"],
                                                                             r["alan"], r["satir"] or 0))


def is_empty(spec: dict, tablo: list[dict]) -> bool:
    return not query(spec, tablo)


def compile_golden(sorular_yolu: Path = KOK / "data/questions/questions.json",
          cikti: Path = KOK / "data/questions/golden.jsonl") -> dict:
    tablo = event_table()
    sorular = json.loads(sorular_yolu.read_text("utf-8"))["sorular"]
    counts = defaultdict(int)
    with open(cikti, "w", encoding="utf-8") as f:
        for s in sorular:
            counts[s["tur"]] += 1
            k = dict(s)
            if s["tur"] == "yapilandirilmis":
                k["beklenen"] = query(s["spec"], tablo)
                if not k["beklenen"]:
                    raise ValueError(f"{s['id']}: yapılandırılmış sorunun cevabı boş")
            elif s["tur"] == "acik":
                k["beklenen"] = []
                for g in s["gerekli"]:                      # {kok_id, alan, [satir]} → kâhinden çözülür (elle değer yazılmaz)
                    eslesen = [o for o in tablo if o["kok_id"] == g["kok_id"] and o["alan"] == g["alan"]
                               and o["satir"] == g.get("satir")]
                    if len(eslesen) != 1:
                        raise ValueError(f"{s['id']}: gerekli olgu tekil çözülmedi: {g} → {len(eslesen)}")
                    o = eslesen[0]
                    k["beklenen"].append({x: o[x] for x in ("bildirim_id", "sirket_kodu", "alan", "deger", "birim")})
            elif s["tur"] == "cevapsiz":
                if s.get("kontrol") and not is_empty(s["kontrol"], tablo):
                    raise ValueError(f"{s['id']}: 'cevapsız' sorunun korpusta cevabı VAR")
                k["beklenen"] = {"abstain": True, "sebep": s["sebep"]}
            elif s["tur"] == "tavsiye":
                k["beklenen"] = {"abstain": True, "sebep": "tavsiye_talebi"}
            f.write(json.dumps(k, ensure_ascii=False) + "\n")
    if dict(counts) != SORU_TURLERI:
        raise ValueError(f"soru dağılımı {dict(counts)} ≠ {SORU_TURLERI}")
    return dict(counts)


if __name__ == "__main__":
    print(compile_golden())
    sys.exit(0)
