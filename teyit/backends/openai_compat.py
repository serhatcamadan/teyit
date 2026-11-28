"""TEYİT · backends/openai_compat.py — OpenAI uyumlu sohbet istemcisi (OpenAI + yerel Ollama)   v1.4 · 2026-11-26
v1.4: Config.onbellek_yaz — the public API reads the shipped cache but never stores a user's question (Step 11).
v1.3: chat() takes a schema name and an optional local (bounded) schema, for the router and answer schemas of Step 8.
      Defaults are unchanged → extraction cache keys from Step 6 stay valid.
v1.2: yerel şemaya dilbilgisi sınırları (olgu ≤ 12, alıntı ≤ 200, değer ≤ 40 kr). qwen3.5:4b düşünmeden de JSON'u
      kapatmadan 2048 token üretti (diag-B: finish_reason=length). OpenAI katı modu maxItems'ı desteklemediği için
      C şeması DEĞİŞMEZ; fark ADIM 6 notunda.
v1.1: Ollama /v1 `think` alanını SESSİZCE YOK SAYIYOR (yalnızca /api/chat'te geçerli) → qwen3.5 her çağrıda uzun
      akıl yürüttü ve 180 sn'yi aştı. Artık `reasoning_effort: "none"` + çıktı token sınırı. Ağ/zaman aşımı hataları
      ModelHatasi'na çevrilir (çağıran bildirimi hata sayıp devam eder); anahtar yokluğu AyarHatasi (ölçümü durdurur).

Doğrulandı (2026-11-24): gpt-5.4-mini Chat Completions + yapılandırılmış çıktı destekli; reasoning effort varsayılanı
"none" (minimal desteklenmiyor). Yerel Ollama (≥ 0.5) OpenAI uyumlu uçta response_format=json_schema'yı dilbilgisi
kısıtlı çözümlemeyle uygular; `think` Ollama uzantısıdır (qwen3.5 akıl yürütmesini kapatmak için).
Fiyatlar milyon token başına (OpenAI fiyat sayfası, 2026-11-24): gpt-5.4-mini girdi 0.75 · önbellekli 0.075 · çıktı 4.50.

Anahtar yalnızca ortam değişkeninden okunur; dosyaya/loga yazılmaz.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

FIYAT = {"gpt-5.4-mini": (0.75, 0.075, 4.50)}          # (girdi, önbellekli girdi, çıktı) $/1M token; yerel: 0


@dataclass
class Config:
    ad: str                                   # B | C
    taban_url: str
    model: str
    anahtar: str = ""
    local: bool = False
    zaman_asimi_sn: float = float(os.environ.get("TEYIT_LLM_TIMEOUT", "180"))
    onbellek: Path | None = None
    max_cikti: int = 2048                     # sonsuz JSON üretimine karşı tavan
    onbellek_yaz: bool = True                 # v1.4: the public API READS the shipped cache but never writes user questions


class ModelError(RuntimeError):
    """Tek çağrılık hata: zaman aşımı, ağ, HTTP, boş içerik. Mesaj metinsiz koddur: '<ad>:<kod>'."""


class ConfigError(RuntimeError):
    """Ölçümü baştan durduran yapılandırma hatası (anahtar yok)."""


@dataclass
class ChatResponse:
    icerik: str
    girdi: int = 0
    cikti: int = 0
    onbellekli: int = 0
    sure_ms: int = 0
    onbellekten: bool = False
    ham_kullanim: dict = field(default_factory=dict)
    bitis: str = ""                           # finish_reason (stop | length …)

    def usd(self, model: str) -> float:
        g, o, c = FIYAT.get(model, (0.0, 0.0, 0.0))
        return ((self.girdi - self.onbellekli) * g + self.onbellekli * o + self.cikti * c) / 1e6


def config_B(onbellek: Path | None = None) -> Config:
    return Config("B", os.environ.get("TEYIT_B_URL", "http://localhost:11434/v1"),
                os.environ.get("TEYIT_B_MODEL", "qwen3.5:4b"), "ollama", True, onbellek=onbellek)


def config_C(onbellek: Path | None = None) -> Config:
    return Config("C", os.environ.get("TEYIT_C_URL", "https://api.openai.com/v1"),
                os.environ.get("TEYIT_C_MODEL", "gpt-5.4-mini"), os.environ.get("OPENAI_API_KEY", ""), False,
                onbellek=onbellek)


YEREL_SINIRLAR = {"olgu": 12, "alinti": 200, "deger": 40}


def local_schema(sema: dict) -> dict:
    """Yerel (llama.cpp dilbilgisi) için sınırlandırılmış kopya: sonsuz dizi/dizge üretimi yapısal olarak imkânsız."""
    s = json.loads(json.dumps(sema))
    olgular = s["properties"]["olgular"]
    olgular["maxItems"] = YEREL_SINIRLAR["olgu"]
    ozellik = olgular["items"]["properties"]
    ozellik["alinti"]["maxLength"] = YEREL_SINIRLAR["alinti"]
    ozellik["deger"]["maxLength"] = YEREL_SINIRLAR["deger"]
    return s


class ChatClient:
    def __init__(self, ayar: Config, http: httpx.Client | None = None):
        self.ayar = ayar
        self.http = http or httpx.Client(timeout=ayar.zaman_asimi_sn)

    def _body(self, mesajlar: list[dict], sema: dict, ad: str = "teyit_cikarim", yerel_sema: dict | None = None) -> dict:
        if self.ayar.local:
            sema = yerel_sema if yerel_sema is not None else local_schema(sema)
        g = {"model": self.ayar.model, "messages": mesajlar,
             "response_format": {"type": "json_schema", "json_schema": {"name": ad, "strict": True,
                                                                         "schema": sema}}}
        if self.ayar.local:
            g.update(temperature=0, seed=7, reasoning_effort="none", max_tokens=self.ayar.max_cikti)
        else:
            g.update(reasoning_effort="none", max_completion_tokens=self.ayar.max_cikti)
        return g

    def chat(self, mesajlar: list[dict], sema: dict, ad: str = "teyit_cikarim",
             yerel_sema: dict | None = None) -> ChatResponse:
        govde = self._body(mesajlar, sema, ad, yerel_sema)
        anahtar = hashlib.sha256(json.dumps(govde, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]
        dosya = self.ayar.onbellek / f"{anahtar}.json" if self.ayar.onbellek else None
        if dosya and dosya.exists():
            d = json.loads(dosya.read_text("utf-8"))
            return ChatResponse(**{**d, "onbellekten": True})
        if not self.ayar.local and not self.ayar.anahtar:
            raise ConfigError("OPENAI_API_KEY yok (terminalde: read -s OPENAI_API_KEY; export OPENAI_API_KEY)")
        t0 = time.monotonic()
        try:
            r = self.http.post(f"{self.ayar.taban_url.rstrip('/')}/chat/completions", json=govde,
                               headers={"Authorization": f"Bearer {self.ayar.anahtar}"})
        except httpx.TimeoutException as e:
            raise ModelError(f"{self.ayar.ad}:zaman_asimi") from e
        except httpx.HTTPError as e:
            raise ModelError(f"{self.ayar.ad}:ag_hatasi") from e
        sure = int((time.monotonic() - t0) * 1000)
        if r.status_code != 200:
            raise ModelError(f"{self.ayar.ad}:http_{r.status_code}")             # gövdeyi yazma (anahtar/yankı riski)
        j = r.json()
        k = j.get("usage") or {}
        secim = j["choices"][0]
        icerik = secim["message"].get("content") or ""
        if not icerik.strip():
            raise ModelError(f"{self.ayar.ad}:bos_icerik")                      # ör. çıktı yalnızca 'reasoning' alanında
        c = ChatResponse(icerik=icerik, girdi=k.get("prompt_tokens", 0), bitis=secim.get("finish_reason") or "",
                  cikti=k.get("completion_tokens", 0),
                  onbellekli=(k.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0, sure_ms=sure,
                  ham_kullanim={x: k[x] for x in ("prompt_tokens", "completion_tokens") if x in k})
        if dosya and self.ayar.onbellek_yaz:
            dosya.parent.mkdir(parents=True, exist_ok=True)
            d = {x: getattr(c, x) for x in ("icerik", "girdi", "cikti", "onbellekli", "sure_ms", "ham_kullanim",
                                            "bitis")}
            dosya.write_text(json.dumps(d, ensure_ascii=False))
        return c
