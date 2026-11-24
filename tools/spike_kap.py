"""TEYİT · tools/spike_kap.py — Adım 1 KAP erişim spike'ı              v1.1 · 2026-11-24
🧪 make spike          (≈ 25 istek, ≥2 sn aralık → ~1–1,5 dk; ikinci koşu önbellekten, ağa çıkmaz)

Soruları (tahminler docs/step-01-spike.md'de, ÖLÇMEDEN ÖNCE yazıldı):
  S1 robots.txt ne diyor? Liste API'si ve /tr/Bildirim/ yolu izinli mi?
  S2 Dürüst User-Agent ile WAF geçiliyor mu?
  S3 Liste API'si hangi alanları veriyor; 4 türümüz konu adıyla ayrışıyor mu; düzeltme/güncelleme bayrağı listede var mı?
  S4 Detay sayfası: içerik ham HTML'de mi (SSR) yoksa JS kabuğu mu? Form alanları etiket→değer yapısında mı?
     Taksonomi eleman adları (ör. oda_…) HTML'de var mı (ayrıştırıcı Türkçe etiket yerine bunlara bağlanabilir mi)?
  S5 Ekler: kaç bildirimde PDF eki var (kapsam dışı, yalnızca sayı)?

Çıktılar
  docs/spike-01-measurement.json         → REPOYA GİRER: yalnızca sayılar, bool'lar, HTML yapı adları (class/attr), bildirim ID'leri.
  data/real/_spike/local.json    → YEREL (gitignored): form etiket listeleri, taksonomi adları, robots metni.
Kaynak metinden türetilmiş hiçbir içerik (değer, alıntı, özet) repo dosyasına yazılmaz.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from teyit.kap_client import DETAY_URL, LISTE_URL, AccessBlocked, Config, KapClient, RobotsBlocked
from teyit.normalize import ascii_fold, tr_lower

TURLER = {
    "geri_alim": "Payların Geri Alınmasına İlişkin Bildirim",
    "kar_payi": "Kar Payı Dağıtım İşlemlerine İlişkin Bildirim",
    "sermaye": "Sermaye Artırımı - Azaltımı İşlemlerine İlişkin Bildirim",
    "oda_genel": "Özel Durum Açıklaması (Genel)",
}
# Şablon etiketleri (KAP form şablonundan; şirket içeriği değil). Ham HTML'de geçiyorsa içerik sunucuda render ediliyor.
BEKLENEN_ETIKET = {
    "geri_alim": ["Ödenecek Azami Tutar", "Geri Alıma Konu Pay Miktarı"],
    "kar_payi": ["Nakit Kar Payı", "Stopaj Oranı"],
    "sermaye": ["Mevcut Sermaye", "Ulaşılacak Sermaye"],
    "oda_genel": ["Açıklamalar", "Düzeltme mi"],
}
TAKSONOMI = re.compile(r"\b([a-z]{2,8})_([A-Z][A-Za-z0-9]{3,})\b")


def norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", ascii_fold(tr_lower(s or "")))


class StructureParser(HTMLParser):
    """Yapı istatistiği: tag/class/attr sayıları, script türleri, olası etiket→değer çiftleri (yalnızca etiketler)."""

    ETIKET_SINIF = re.compile(r"(field-title|label|baslik|title)", re.IGNORECASE)

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tag, self.sinif, self.attr = Counter(), Counter(), Counter()
        self.script_turleri, self.script_idleri = Counter(), Counter()
        self.gorunur_karakter = 0
        self._script = self._etiket_hucresi = False
        self.etiketler: list[str] = []          # YEREL dosyaya gider
        self.tablo = 0

    def handle_starttag(self, tag, attrs):
        self.tag[tag] += 1
        a = dict(attrs)
        for k in a:
            if k.startswith("data-") or k in ("id", "name", "itemprop"):
                self.attr[k] += 1
        for c in (a.get("class") or "").split():
            self.sinif[c] += 1
        if tag == "table":
            self.tablo += 1
        if tag == "script":
            self._script = True
            self.script_turleri[a.get("type") or "js"] += 1
            if a.get("id"):
                self.script_idleri[a["id"]] += 1
        self._etiket_hucresi = bool(self.ETIKET_SINIF.search(a.get("class") or ""))

    def handle_endtag(self, tag):
        if tag == "script":
            self._script = False

    def handle_data(self, data):
        if self._script:
            return
        t = data.strip()
        self.gorunur_karakter += len(t)
        if self._etiket_hucresi and t and len(t) < 160:
            self.etiketler.append(t)
            self._etiket_hucresi = False


def inspect_html(html: str, tur: str) -> tuple[dict, dict]:
    y = StructureParser()
    y.feed(html)
    a = norm_key(html)
    taks = Counter(m.group(1) for m in TAKSONOMI.finditer(html))
    olcum = {
        "bayt": len(html.encode()),
        "gorunur_karakter": y.gorunur_karakter,
        "beklenen_etiket_ham_htmlde": all(norm_key(e) in a for e in BEKLENEN_ETIKET[tur]),
        "next_data_json": "__NEXT_DATA__" in html,
        "next_rsc_akisi": "self.__next_f" in html,
        "tablo_sayisi": y.tablo,
        "etiket_adayi_sayisi": len(y.etiketler),
        "taksonomi_onekleri": dict(taks.most_common(8)),
        "en_sik_siniflar": [c for c, _ in y.sinif.most_common(25)],
        "attr_sayilari": dict(y.attr.most_common(10)),
        "script_turleri": dict(y.script_turleri),
        "script_idleri": list(y.script_idleri)[:10],
    }
    isolated = {"etiketler": y.etiketler[:200],
             "taksonomi_adlari": sorted({m.group(0) for m in TAKSONOMI.finditer(html)})[:300]}
    return olcum, isolated


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=14, help="liste penceresi (bugünden geriye)")
    p.add_argument("--per-type", type=int, default=5)
    p.add_argument("--budget", type=int, default=40)
    p.add_argument("--seed", type=int, default=1)
    g = p.parse_args()

    ist = KapClient(Config(istek_butcesi=g.budget, onbellek=KOK / "data/real/cache",
                         durdurma=KOK / "data/real/KAP_STOPPED"))
    olcum: dict = {"surum": "spike-01 v1.1", "tarih": datetime.now(UTC).date().isoformat(), "ua": ist.ayar.ua}
    isolated: dict = {}
    cikti_repo, cikti_yerel = KOK / "docs/spike-01-measurement.json", KOK / "data/real/_spike/local.json"

    def write():
        cikti_repo.write_text(json.dumps(olcum, ensure_ascii=False, indent=1) + "\n")
        cikti_yerel.parent.mkdir(parents=True, exist_ok=True)
        cikti_yerel.write_text(json.dumps(isolated, ensure_ascii=False, indent=1) + "\n")

    # S1 robots
    try:
        olcum["robots"] = ist.load_robots()
    except RobotsBlocked as e:
        olcum["robots"], olcum["durdu"] = "hata", f"S1: {type(e).__name__}"
        olcum["robots_sebep"], olcum["yonlendirme"] = ist.sayac.robots_sebep, ist.sayac.yonlendirme
        write(); print(f"DUR: robots okunamadı ({ist.sayac.robots_sebep}) → fail-closed. docs/spike-01-measurement.json")
        return 2
    olcum["robots_izin"] = {"liste_api": ist.is_allowed(LISTE_URL), "detay": ist.is_allowed(DETAY_URL.format(id=1)),
                            "api_genel": ist.is_allowed("https://www.kap.org.tr/tr/api/x")}
    robots_dosya = next((f for f in (KOK / "data/real/cache").glob("*.json")
                         if json.loads(f.read_text()).get("url", "").endswith("/robots.txt")), None)
    if robots_dosya:
        isolated["robots_txt"] = robots_dosya.with_suffix(".bin").read_text("utf-8", "replace")[:4000]
    olcum["yonlendirme"] = ist.sayac.yonlendirme
    print("S1 robots:", olcum["robots"], olcum["robots_izin"], ist.sayac.yonlendirme or "")

    # S2–S3 liste
    bitis = datetime.now(UTC).date()
    bas = bitis - timedelta(days=g.days)
    try:
        satirlar = ist.list_disclosures(bas.isoformat(), bitis.isoformat())
    except (AccessBlocked, RobotsBlocked) as e:
        olcum["durdu"] = f"S2/S3: {type(e).__name__}: {str(e)[:80]}"
        write(); print("DUR:", olcum["durdu"]); return 3
    olcum["liste"] = {"pencere_gun": g.days, "satir": len(satirlar),
                      "alan_adlari": sorted({k for s in satirlar for k in s})}
    konu = Counter(s.get("subject") or "" for s in satirlar)
    hedef = {t: norm_key(ad) for t, ad in TURLER.items()}
    secilen: dict[str, list[dict]] = defaultdict(list)
    for s in satirlar:
        for t, h in hedef.items():
            if norm_key(s.get("subject") or "") == h:
                secilen[t].append(s)
    olcum["liste"]["tur_sayilari"] = {t: len(v) for t, v in secilen.items()}
    olcum["liste"]["duzeltme_bayragi"] = {t: sum(bool(s.get("isCorrective")) for s in v) for t, v in secilen.items()}
    olcum["liste"]["ekli"] = {t: sum(bool(s.get("hasAttachment") or (s.get("attachmentCount") or 0) > 0) for s in v)
                              for t, v in secilen.items()}
    olcum["liste"]["farkli_konu_sayisi"] = len(konu)
    isolated["konu_dagilimi_ilk40"] = konu.most_common(40)   # konu adları KAP şablon adlarıdır; yine de yerelde
    print("S3 liste:", len(satirlar), "satır ·", olcum["liste"]["tur_sayilari"])

    # S4 detay
    rnd = random.Random(g.seed)
    olcum["detay"], isolated["detay"] = {}, {}
    for t, v in secilen.items():
        ornek = rnd.sample(v, min(g.per_type, len(v)))
        for s in ornek:
            bid = int(s["disclosureIndex"])
            try:
                y = ist.detail_html(bid)
            except (AccessBlocked, RobotsBlocked) as e:
                olcum["durdu"] = f"S4: {type(e).__name__}"
                write(); print("DUR:", olcum["durdu"]); return 4
            o, yl = inspect_html(y.govde.decode("utf-8", "replace"), t)
            o.update(durum=y.durum, icerik_turu=y.icerik_turu.split(";")[0])
            olcum["detay"][str(bid)] = {"tur": t, **o}
            isolated["detay"][str(bid)] = yl
            print(f"S4 {t:10} {bid}  http={y.durum}  ssr={o['beklenen_etiket_ham_htmlde']}  "
                  f"tablo={o['tablo_sayisi']}  etiket={o['etiket_adayi_sayisi']}  taks={o['taksonomi_onekleri']}")

    olcum["ozet"] = {
        "ag_istegi": ist.sayac.ag, "onbellek": ist.sayac.onbellek,
        "ssr_orani": round(sum(d["beklenen_etiket_ham_htmlde"] for d in olcum["detay"].values())
                           / max(1, len(olcum["detay"])), 3),
        "taksonomi_var": sum(bool(d["taksonomi_onekleri"]) for d in olcum["detay"].values()),
        "bildirim_idleri": {t: sorted(int(k) for k, d in olcum["detay"].items() if d["tur"] == t) for t in TURLER},
    }
    write()
    print("ÖZET:", json.dumps(olcum["ozet"], ensure_ascii=False))
    print("→ docs/spike-01-measurement.json (repo) · data/real/_spike/local.json (yerel)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
