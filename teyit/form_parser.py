"""TEYİT · form_parser.py — [A] deterministik ayrıştırıcı (model YOK)          v1.1 · 2026-11-24
v1.1: etiketteki BAZ ifadesi ("1 TL Nominal Değerli Paya …") birim çıkarımından önce atılır. v1, kar payının pay başına
      brüt/net tutarını nominal_TL okuyordu (66 hata, ilk ölçüm F1 0.863) — H3 tuzağına ayrıştırıcının kendisi düştü.
      "Nominal" yalnızca ölçülen miktarı nitelediğinde birimdir: "Nominal Tutarı (TL)", "(Nominal TL)".

Girdi: FormDisclosure (kaynaktan bağımsız ara biçim). Okuyucular:
  • read_synthetic_html(html)  — "Kurgusal Borsa" kb-* HTML'i (bu dosyada)
  • gerçek KAP HTML okuyucusu — Adım 4b'de, elle kaydedilen örneklerin yapısı görülünce (ADR-0001)
Çıktı: [Olay] — her olay kaynaktaki bir ALT DİZEYE dayanır (kaynak_ifade); dayanmayan olay üretilmez (Kapı 2'nin
deterministik hali; testli).

Form türleri (geri alım / kar payı / sermaye): etiket sözlüğü → alan; değer numbers_tr.py ile. Birim önceliği:
  1) değerin kendi birimi ("( 40.000.000 Nominal TL)") → 2) etiketteki birim ("(TL)", "(%)") → 3) şemanın varsayılanı
  (yalnızca kaynak birim vermiyorsa; birim_kaynagi="sema" olarak işaretlenir).
Tablo (geri alım işlemleri): başlık → alan; birim başlıktan ("Nominal Tutarı (TL)" → nominal_TL; "(TL/Adet)" → TL).
ÖDA serbest metni — TABAN ÇİZGİ, bilerek genel kurallar: olay türü anahtar kelimeyle; tutar = para birimli ilk sayı
(nominal ve yüzde hariç); tarih = ilk tarih; süre = "N ay"; karşı taraf ÇIKARILMAZ (isim tanıma yok → LLM'in işi).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

from .numbers_tr import Number, Unit, extract_numbers, fold


@dataclass
class FormDisclosure:
    id: int
    tur: str                                   # geri_alim | kar_payi | sermaye | oda_genel
    alanlar: list[tuple[str, str]] = field(default_factory=list)
    tablo: dict | None = None
    aciklama: str = ""


@dataclass(frozen=True)
class Event:
    bildirim_id: int
    alan: str
    deger: str                                 # Decimal metni (sabit gösterim) | yyyymmdd | metin
    birim: str
    kaynak_ifade: str                          # kaynakta birebir geçen alt dize
    konum: str                                 # alan | tablo | aciklama | bayrak
    satir: int | None = None
    yontem: str = "A"
    birim_kaynagi: str = "kaynak"              # kaynak | etiket | sema


# ---- etiket sözlüğü ------------------------------------------------------------------------------------------
def label_key(etiket: str) -> str:
    k = re.sub(r"\([^)]*\)", " ", fold(etiket))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", k).split())


SOZLUK: dict[str, dict[str, tuple[str, Unit]]] = {
    "geri_alim": {
        "yonetim kurulu karar tarihi": ("karar_tarihi", Unit.DATE),
        "geri alima konu pay miktari": ("azami_pay_nominal", Unit.NOMINAL_TL),
        "odenecek azami tutar": ("azami_tutar", Unit.TL),
    },
    "kar_payi": {
        "1 tl nominal degerli paya odenecek nakit kar payi brut": ("brut_pay_tl", Unit.TL),
        "1 tl nominal degerli paya odenecek nakit kar payi net": ("net_pay_tl", Unit.TL),
        "stopaj orani": ("stopaj_orani", Unit.PERCENT),
        "dagitilacak toplam nakit kar payi tutari": ("toplam_brut", Unit.TL),
        "hak kullanim tarihi": ("hak_kullanim_tarihi", Unit.DATE),
    },
    "sermaye": {
        "yonetim kurulu karar tarihi": ("karar_tarihi", Unit.DATE),
        "kayitli sermaye tavani": ("kayitli_tavan", Unit.TL),
        "mevcut sermaye": ("mevcut_sermaye", Unit.TL),
        "ulasilacak sermaye": ("ulasilacak_sermaye", Unit.TL),
        "bedelli sermaye artirim tutari": ("bedelli", Unit.TL),
        "bedelsiz sermaye artirim tutari": ("bedelsiz", Unit.TL),
    },
}
TABLO_SOZLUK = {"islem tarihi": "islem_tarihi", "isleme konu paylarin nominal tutari": "islem_nominal",
                "islem fiyati": "islem_fiyati"}
BAYRAKLAR = {"yapilan aciklama guncelleme mi": "guncelleme", "yapilan aciklama duzeltme mi": "duzeltme",
             "yapilan aciklama ertelenmis bir aciklama mi": "ertelenmis"}


def ds(d) -> str:
    t = format(d, "f")
    return t.rstrip("0").rstrip(".") if "." in t else t


_BAZ = re.compile(r"\d+\s*(tl|try)\s+nominal\s+deger\w*\s+pay\w*")   # "1 TL nominal değerli paya": hesap bazı, birim değil
_NOMINAL_MIKTAR = re.compile(r"nominal\s+(tutar\w*|tl\b|deger\w*\s*\(\s*tl)")


def _label_unit(etiket: str) -> Unit:
    k = _BAZ.sub(" ", fold(etiket))
    if _NOMINAL_MIKTAR.search(k):
        return Unit.NOMINAL_TL
    if re.search(r"\(\s*%\s*\)", k):
        return Unit.PERCENT
    if re.search(r"\(\s*(tl|try)\b", k):
        return Unit.TL
    return Unit.NONE


def _pick_value(metin: str, tarih_mi: bool) -> Number | None:
    for s in extract_numbers(metin):
        if (s.birim is Unit.DATE) == tarih_mi:
            return s
    return None


def _event(bid, alan, s: Number, metin: str, konum, satir=None, birim=None, kaynagi="kaynak") -> Event:
    b = birim or s.birim
    return Event(bid, alan, ds(s.deger), b.value, metin[s.bas:s.son], konum, satir, "A", kaynagi)


def form_fields(f: FormDisclosure) -> list[Event]:
    sozluk, result = SOZLUK.get(f.tur, {}), []
    for etiket, deger in f.alanlar:
        anahtar = label_key(etiket)
        if anahtar in BAYRAKLAR:
            result.append(Event(f.id, BAYRAKLAR[anahtar], "evet" if fold(deger).startswith("evet") else "hayir",
                              "metin", deger, "bayrak"))
            continue
        if anahtar not in sozluk:
            continue
        alan, sema = sozluk[anahtar]
        s = _pick_value(deger, sema is Unit.DATE)
        if s is None:
            continue
        if s.birim not in (Unit.NONE, Unit.YEAR):
            result.append(_event(f.id, alan, s, deger, "alan"))
        elif (eb := _label_unit(etiket)) is not Unit.NONE:
            result.append(_event(f.id, alan, s, deger, "alan", birim=eb, kaynagi="etiket"))
        else:
            result.append(_event(f.id, alan, s, deger, "alan", birim=sema, kaynagi="sema"))
    return result


def table_rows(f: FormDisclosure) -> list[Event]:
    if not f.tablo:
        return []
    sutunlar = []
    for b in f.tablo["basliklar"]:
        alan = TABLO_SOZLUK.get(label_key(b))
        sutunlar.append((alan, _label_unit(b)))
    result = []
    for i, satir in enumerate(f.tablo["satirlar"]):
        for (alan, birim), hucre in zip(sutunlar, satir, strict=False):
            if alan is None:
                continue
            s = _pick_value(hucre, alan.endswith("tarihi"))
            if s is None:
                continue
            if s.birim is Unit.DATE:
                result.append(_event(f.id, alan, s, hucre, "tablo", i))
            else:
                result.append(_event(f.id, alan, s, hucre, "tablo", i, birim=birim, kaynagi="etiket"))
    return result


# ---- ÖDA taban çizgisi ----------------------------------------------------------------------------------------
_OLAY_TURU = [("kar_payi_odada", r"kar payi"), ("ihale", r"ihale"), ("yeni_is", r"yeni is iliskisi"),
              ("sozlesme", r"sozlesme")]
_PARA = {Unit.TL, Unit.USD, Unit.EUR}
_AY = re.compile(r"\s*ay\w*\b")


def oda_type(metin: str) -> str:
    k = fold(metin)
    return next((t for t, d in _OLAY_TURU if re.search(d, k)), "kapsam_disi")


def oda_baseline(f: FormDisclosure) -> tuple[str, list[Event]]:
    m = f.aciklama
    tur = oda_type(m)
    sayilar = extract_numbers(m)
    k = fold(m)
    result = []
    tarih = next((s for s in sayilar if s.birim is Unit.DATE), None)
    if tarih:
        result.append(_event(f.id, "tarih", tarih, m, "aciklama"))
    para = next((s for s in sayilar if s.birim in _PARA), None)
    if tur in ("sozlesme", "ihale", "yeni_is"):
        if para:
            result.append(_event(f.id, "tutar", para, m, "aciklama"))
        sure = next((s for s in sayilar if s.birim is Unit.NONE and _AY.match(k[s.son:])), None)
        if sure:
            result.append(_event(f.id, "sure_ay", sure, m, "aciklama"))
    elif tur == "kar_payi_odada" and para:
        result.append(_event(f.id, "brut_pay_tl", para, m, "aciklama"))
    return tur, result


def parse(f: FormDisclosure) -> tuple[str, list[Event]]:
    """→ (olay türü, olaylar). Form türlerinde olay türü = bildirim türü."""
    if f.tur == "oda_genel":
        tur, olaylar = oda_baseline(f)
        return tur, form_fields(f) + olaylar
    return f.tur, form_fields(f) + table_rows(f)


# ---- okuyucu: Kurgusal Borsa HTML ------------------------------------------------------------------------------
TUR_KONU = {"Payların Geri Alınmasına İlişkin Bildirim": "geri_alim",
            "Kar Payı Dağıtım İşlemlerine İlişkin Bildirim": "kar_payi",
            "Sermaye Artırımı - Azaltımı İşlemlerine İlişkin Bildirim": "sermaye",
            "Özel Durum Açıklaması (Genel)": "oda_genel"}


class _KbReader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.id = 0
        self.konu = ""
        self.alanlar: list[tuple[str, str]] = []
        self.basliklar: list[str] = []
        self.satirlar: list[list[str]] = []
        self.aciklama = ""
        self._yigin: list[tuple[str, str]] = []
        self._hucre: list[str] | None = None
        self._satir: list[str] = []
        self._tablo = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        sinif = a.get("class") or ""
        if tag == "article":
            self.id = int(a.get("data-id", 0))
        if tag == "table":
            self._tablo = sinif
        if tag == "tr":
            self._satir = []
        if tag in ("td", "th") or (tag == "p" and sinif == "kb-konu") or (tag == "div" and sinif == "kb-aciklama"):
            self._hucre = []
        self._yigin.append((tag, sinif))

    def handle_data(self, data):
        if self._hucre is not None:
            self._hucre.append(data)

    def handle_endtag(self, tag):
        _, sinif = self._yigin.pop() if self._yigin else (tag, "")
        metin = "".join(self._hucre) if self._hucre is not None else ""
        if tag in ("td", "th"):
            self._satir.append(metin)
            self._hucre = None
        elif tag == "p" and sinif == "kb-konu":
            self.konu, self._hucre = metin, None
        elif tag == "div" and sinif == "kb-aciklama":
            self.aciklama, self._hucre = metin, None
        elif tag == "tr":
            if self._tablo == "kb-form" and len(self._satir) == 2:
                self.alanlar.append((self._satir[0], self._satir[1]))
            elif self._tablo == "kb-islemler":
                if not self.basliklar:
                    self.basliklar = self._satir
                else:
                    self.satirlar.append(self._satir)


def read_synthetic_html(html: str) -> FormDisclosure:
    o = _KbReader()
    o.feed(html)
    tablo = {"basliklar": o.basliklar, "satirlar": o.satirlar} if o.basliklar else None
    return FormDisclosure(o.id, TUR_KONU[o.konu], o.alanlar, tablo, o.aciklama)
