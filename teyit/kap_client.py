"""TEYİT · kap_client.py — KAP'a nazik, önbellekli, robots'a saygılı ince istemci   v1.2 · 2026-11-24
v1.2: DURDURMA_DOSYASI varsa hiçbir ağ isteği atılmaz (MKK yanıtı beklenirken; ADR-0001).
v1.1: (1) KAP alan adları içinde en çok 5 yönlendirme elle izlenir (RFC 9309 §2.3.1.2), her atlama bir istek
      sayılır ve 2 sn kuralına uyar. (2) Yalnızca 2xx (ve robots için 4xx) önbelleğe girer; v1 robots'un 3xx/5xx
      yanıtını da önbelleğe yazıyordu → hata kalıcılaşıyordu. (3) Hata sebebi metinsiz kodla kaydedilir.

Neden kendi istemcimiz (ADR-0001):
  • kap-client 1.2.0 ve pykap 0.2.0 bildirim LİSTESİ veriyor, bildirim GÖVDESİNİ (form alanları / serbest metin) vermiyor.
  • kap-client WAF'ı geçmek için tarayıcı taklidi yapan User-Agent kullanıyor. Biz kendimizi DÜRÜSTÇE tanıtırız; WAF
    reddederse sessizce taklide geçmeyiz → AccessBlocked, karar insana (ADR-0001 "açık soru").

Nezaket kuralları (kodla zorlanır, testli):
  • İki istek arası ≥ min_aralik_sn (+ rastgele sapma). Önbellekten gelen yanıt bekleme gerektirmez.
  • Her yanıt diske önbelleğe alınır (data/real/cache, gitignored); aynı istek bir daha ağa çıkmaz.
  • Koşu başına istek bütçesi; aşılırsa BudgetExceeded.
  • robots.txt (RFC 9309): 2xx → kurallar; 4xx → "robots yok" = izinli (kayda geçer); 5xx/bağlantı hatası → HİÇBİR
    şey izinli değil (fail-closed).
  • 401/403/429 → AccessBlocked; tekrar deneme YOK (WAF'la yarışmayız).
"""
from __future__ import annotations

import hashlib
import json
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

TABAN = "https://www.kap.org.tr"
ROBOTS_URL = f"{TABAN}/robots.txt"
LISTE_URL = f"{TABAN}/tr/api/disclosure/members/byCriteria"    # POST, JSON gövde (kap-client 1.2.0 ile aynı)
DETAY_URL = TABAN + "/tr/Bildirim/{id}"                        # GET, HTML
DURDURMA_DOSYASI = Path("data/real/KAP_STOPPED")
KAP_ALANLARI = frozenset({"www.kap.org.tr", "kap.org.tr"})
MAKS_YONLENDIRME = 5
UA = "TeyitArastirma/0.1 (kisisel portfolyo; istekler arasi >=2 sn; github.com/serhatcamadan/teyit)"


class RobotsBlocked(RuntimeError):
    pass


class AccessBlocked(RuntimeError):
    def __init__(self, mesaj: str, durum: int = 0):
        super().__init__(mesaj)
        self.durum = durum


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class Config:
    min_aralik_sn: float = 2.0
    sapma_sn: float = 1.0
    istek_butcesi: int = 60
    zaman_asimi_sn: float = 30.0
    onbellek: Path = Path("data/real/cache")
    ua: str = UA
    durdurma: Path = DURDURMA_DOSYASI


@dataclass
class FetchResponse:
    durum: int
    icerik_turu: str
    govde: bytes
    onbellekten: bool = False


@dataclass
class Counters:
    ag: int = 0
    onbellek: int = 0
    robots_durum: str = "okunmadi"   # okunmadi | kurallar | yok_4xx | hata
    robots_sebep: str = ""           # metinsiz kod: http_503, ag_ConnectTimeout, erisim_403, yonlendirme_dongusu…
    yonlendirme: list[str] = field(default_factory=list)   # "301:www.kap.org.tr->kap.org.tr" (yalnızca alan adları)
    engellenen: list[str] = field(default_factory=list)


class KapClient:
    def __init__(self, ayar: Config | None = None, http: httpx.Client | None = None,
                 saat=time.monotonic, sleep=time.sleep, rastgele=random.random):
        self.ayar = ayar or Config()
        self.http = http or httpx.Client(timeout=self.ayar.zaman_asimi_sn, follow_redirects=False,
                                         headers={"User-Agent": self.ayar.ua, "Accept-Language": "tr-TR,tr;q=0.9"})
        self._saat, self._uyu, self._rastgele = saat, sleep, rastgele
        self._son: float | None = None
        self._robots: RobotFileParser | None = None
        self.sayac = Counters()

    # ---- robots ---------------------------------------------------------------------------------------------
    def load_robots(self) -> str:
        """robots.txt'yi okur; durumu döndürür. Ham metni ÖNBELLEĞE yazar (yerel inceleme için)."""
        try:
            y = self._request("GET", ROBOTS_URL, robots_kontrolu=False)
        except (httpx.HTTPError, AccessBlocked, ValueError) as e:
            self.sayac.robots_durum = "hata"
            self.sayac.robots_sebep = (f"erisim_{e.durum}" if isinstance(e, AccessBlocked)
                                       else f"ag_{type(e).__name__}"[:64])
            raise RobotsBlocked(f"robots.txt okunamadı ({type(e).__name__}); fail-closed") from e
        rp = RobotFileParser()
        if 200 <= y.durum < 300:
            rp.parse(y.govde.decode("utf-8", "replace").splitlines())
            self.sayac.robots_durum = "kurallar"
        elif 400 <= y.durum < 500:
            rp.parse([])                         # RFC 9309 §2.3.1.3: erişilemeyen (4xx) robots → kısıt yok
            self.sayac.robots_durum = "yok_4xx"
        else:
            self.sayac.robots_durum, self.sayac.robots_sebep = "hata", f"http_{y.durum}"
            raise RobotsBlocked(f"robots.txt HTTP {y.durum}; fail-closed")
        self._robots = rp
        return self.sayac.robots_durum

    def is_allowed(self, url: str) -> bool:
        if self._robots is None:
            return False                         # robots okunmadan hiçbir şey izinli değil
        return self._robots.can_fetch(self.ayar.ua.split("/")[0], url)

    # ---- düşük seviye ---------------------------------------------------------------------------------------
    def _cache_key(self, yontem: str, url: str, govde: dict | None) -> str:
        ham = json.dumps([yontem, url, govde], sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(ham.encode()).hexdigest()[:32]

    def _wait(self) -> None:
        if self._son is not None:
            gecen = self._saat() - self._son
            hedef = self.ayar.min_aralik_sn + self.ayar.sapma_sn * self._rastgele()
            if gecen < hedef:
                self._uyu(hedef - gecen)

    def _request(self, yontem: str, url: str, govde: dict | None = None, robots_kontrolu: bool = True) -> FetchResponse:
        if urlsplit(url).netloc not in KAP_ALANLARI:
            raise ValueError("yalnızca KAP alan adına istek atılır")
        if robots_kontrolu and not self.is_allowed(url):
            self.sayac.engellenen.append(urlsplit(url).path)
            raise RobotsBlocked(f"robots izin vermiyor: {urlsplit(url).path}")
        k = self._cache_key(yontem, url, govde)
        dosya, meta = self.ayar.onbellek / f"{k}.bin", self.ayar.onbellek / f"{k}.json"
        if dosya.exists() and meta.exists():
            m = json.loads(meta.read_text())
            self.sayac.onbellek += 1
            return FetchResponse(m["durum"], m["icerik_turu"], dosya.read_bytes(), onbellekten=True)

        hedef = url
        for _ in range(MAKS_YONLENDIRME + 1):
            r = self._network(yontem, hedef, govde)
            if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                yeni = urljoin(hedef, r.headers["location"])
                if urlsplit(yeni).netloc not in KAP_ALANLARI:
                    raise AccessBlocked(f"KAP dışına yönlendirme ({urlsplit(yeni).netloc})", r.status_code)
                if robots_kontrolu and not self.is_allowed(yeni):
                    raise RobotsBlocked(f"yönlendirme hedefi robots'ta yasak: {urlsplit(yeni).path}")
                self.sayac.yonlendirme.append(f"{r.status_code}:{urlsplit(hedef).netloc}->{urlsplit(yeni).netloc}")
                if r.status_code == 303:
                    yontem, govde = "GET", None
                hedef = yeni
                continue
            break
        else:
            raise AccessBlocked("yönlendirme döngüsü", 310)

        if r.status_code in (401, 403, 429):
            raise AccessBlocked(f"HTTP {r.status_code} ({urlsplit(hedef).path}); tekrar denenmeyecek", r.status_code)
        y = FetchResponse(r.status_code, r.headers.get("content-type", ""), r.content)
        onbellege = 200 <= r.status_code < 300 or (url == ROBOTS_URL and 400 <= r.status_code < 500)
        if onbellege:
            self.ayar.onbellek.mkdir(parents=True, exist_ok=True)
            dosya.write_bytes(y.govde)
            meta.write_text(json.dumps({"durum": y.durum, "icerik_turu": y.icerik_turu, "url": url, "son_url": hedef,
                                        "zaman": time.strftime("%Y-%m-%dT%H:%M:%S%z")}))
        return y

    def _network(self, yontem: str, url: str, govde: dict | None) -> httpx.Response:
        """Tek ağ isteği: bütçe + 2 sn kuralı burada; yönlendirme atlamaları da buradan geçer."""
        if self.ayar.durdurma.exists():
            raise AccessBlocked(f"{self.ayar.durdurma} var: KAP'a istek durduruldu (ADR-0001)", 0)
        if self.sayac.ag >= self.ayar.istek_butcesi:
            raise BudgetExceeded(f"istek bütçesi ({self.ayar.istek_butcesi}) doldu")
        self._wait()
        self.sayac.ag += 1
        try:
            return self.http.request(yontem, url, json=govde,
                                     headers={"Accept": "application/json"} if govde is not None else None)
        finally:
            self._son = self._saat()

    # ---- KAP işlemleri --------------------------------------------------------------------------------------
    def list_disclosures(self, baslangic: str, bitis: str) -> list[dict]:
        """Tarih aralığındaki tüm şirket bildirimlerinin üst verisi (YYYY-MM-DD). Konu filtresi istemci tarafında."""
        govde = {"fromDate": baslangic, "toDate": bitis, "memberType": "", "mkkMemberOidList": [],
                 "inactiveMkkMemberOidList": [], "disclosureClass": "", "subjectList": [], "isLate": "",
                 "mainSector": "", "sector": "", "subSector": "", "marketOid": "", "index": "", "bdkReview": "",
                 "bdkMemberOidList": [], "year": "", "term": "", "ruleType": "", "period": "", "fromSrc": False,
                 "srcCategory": "", "disclosureIndexList": []}
        y = self._request("POST", LISTE_URL, govde)
        if not 200 <= y.durum < 300:
            raise RuntimeError(f"liste HTTP {y.durum}")
        veri = json.loads(y.govde)
        satirlar = veri if isinstance(veri, list) else veri.get("data") or veri.get("disclosures") or []
        return [s.get("disclosureBasic", s) for s in satirlar]

    def detail_html(self, bildirim_id: int) -> FetchResponse:
        return self._request("GET", DETAY_URL.format(id=int(bildirim_id)))
