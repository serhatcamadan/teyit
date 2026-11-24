"""TEYİT · backends/openai_compat.py — OpenAI uyumlu sohbet istemcisi (OpenAI + yerel Ollama)   v1 · 2026-11-24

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
    isolated: bool = False
    zaman_asimi_sn: float = 180.0
    onbellek: Path | None = None


@dataclass
class ChatResponse:
    icerik: str
    girdi: int = 0
    cikti: int = 0
    onbellekli: int = 0
    sure_ms: int = 0
    onbellekten: bool = False
    ham_kullanim: dict = field(default_factory=dict)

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


class ChatClient:
    def __init__(self, ayar: Config, http: httpx.Client | None = None):
        self.ayar = ayar
        self.http = http or httpx.Client(timeout=ayar.zaman_asimi_sn)

    def _body(self, mesajlar: list[dict], sema: dict) -> dict:
        g = {"model": self.ayar.model, "messages": mesajlar,
             "response_format": {"type": "json_schema", "json_schema": {"name": "teyit_cikarim", "strict": True,
                                                                         "schema": sema}}}
        if self.ayar.isolated:
            g.update(temperature=0, seed=7, think=False)
        else:
            g.update(reasoning_effort="none")
        return g

    def chat(self, mesajlar: list[dict], sema: dict) -> ChatResponse:
        govde = self._body(mesajlar, sema)
        anahtar = hashlib.sha256(json.dumps(govde, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]
        dosya = self.ayar.onbellek / f"{anahtar}.json" if self.ayar.onbellek else None
        if dosya and dosya.exists():
            d = json.loads(dosya.read_text("utf-8"))
            return ChatResponse(**{**d, "onbellekten": True})
        if not self.ayar.isolated and not self.ayar.anahtar:
            raise RuntimeError("OPENAI_API_KEY yok (terminalde: read -s OPENAI_API_KEY; export OPENAI_API_KEY)")
        t0 = time.monotonic()
        r = self.http.post(f"{self.ayar.taban_url.rstrip('/')}/chat/completions", json=govde,
                           headers={"Authorization": f"Bearer {self.ayar.anahtar}"})
        sure = int((time.monotonic() - t0) * 1000)
        if r.status_code != 200:
            raise RuntimeError(f"{self.ayar.ad} HTTP {r.status_code}")           # gövdeyi yazma (anahtar/yankı riski)
        j = r.json()
        k = j.get("usage") or {}
        c = ChatResponse(icerik=j["choices"][0]["message"]["content"] or "", girdi=k.get("prompt_tokens", 0),
                  cikti=k.get("completion_tokens", 0),
                  onbellekli=(k.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0, sure_ms=sure,
                  ham_kullanim={x: k[x] for x in ("prompt_tokens", "completion_tokens") if x in k})
        if dosya:
            dosya.parent.mkdir(parents=True, exist_ok=True)
            d = {x: getattr(c, x) for x in ("icerik", "girdi", "cikti", "onbellekli", "sure_ms", "ham_kullanim")}
            dosya.write_text(json.dumps(d, ensure_ascii=False))
        return c
