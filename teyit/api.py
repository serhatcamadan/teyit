"""TEYİT · api.py — HTTP koruma katmanı (iskelet)                      v0.1 · 2026-11-23
Kalkan api.py v1.2'den KOPYA: RateLimiter (IP başına kayan pencere), Kuyruk (1 çalışan + sınırlı bekleyen, fazlası 503),
güvenlik başlıkları (CSP yalnızca kendi kaynağı, nosniff, no-referrer, DENY, no-store), güvenilir vekil XFF kuralı.
Uç noktalar Adım 11'de eklenir; şimdilik yalnızca /saglik.
🧪 uvicorn teyit.api:uygulama --factory --host 127.0.0.1 --port 8001
"""
from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque

from . import __version__

CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


class RateLimiter:
    """IP başına kayan pencere; bellekte (tek süreç)."""

    def __init__(self, dakika: int, gun: int):
        self.dakika, self.gun = dakika, gun
        self.k: dict[str, deque] = defaultdict(deque)
        self.kilit = threading.Lock()

    def allow(self, ip: str, simdi: float | None = None) -> tuple[bool, int]:
        simdi = time.time() if simdi is None else simdi
        with self.kilit:
            q = self.k[ip]
            while q and simdi - q[0] > 86400:
                q.popleft()
            son_dk = [t for t in q if simdi - t <= 60]
            if len(son_dk) >= self.dakika:
                return False, int(60 - (simdi - son_dk[0])) + 1
            if len(q) >= self.gun:
                return False, int(86400 - (simdi - q[0])) + 1
            q.append(simdi)
            if len(self.k) > 50_000:
                for eski in list(self.k)[:10_000]:
                    del self.k[eski]
            return True, 0


class WorkQueue:
    """Aynı anda 1 pahalı çağrı (embedding/LLM); en çok `maks` bekleyen."""

    def __init__(self, maks: int):
        self.calisan = threading.Semaphore(1)
        self.yer = threading.BoundedSemaphore(maks + 1)

    def __enter__(self):
        if not self.yer.acquire(blocking=False):
            from fastapi import HTTPException
            raise HTTPException(503, "Sistem şu an meşgul, lütfen birazdan tekrar deneyin.")
        return self

    def wait(self, sn: float) -> bool:
        return self.calisan.acquire(timeout=sn)

    def release(self):
        self.calisan.release()

    def __exit__(self, *a):
        self.yer.release()


def client_ip(request, guvenilir_vekil: bool) -> str:
    """XFF yalnızca güvenilir tek vekil (Caddy) arkasında ve yalnızca SON öğe (Caddy'nin yazdığı)."""
    if guvenilir_vekil and (xff := request.headers.get("x-forwarded-for")):
        return xff.split(",")[-1].strip()
    return request.client.host if request.client else "?"


def create_app():
    from fastapi import FastAPI, Request

    app = FastAPI(title="Teyit", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.vekil = os.environ.get("TEYIT_GUVENILIR_VEKIL", "0") == "1"

    @app.middleware("http")
    async def basliklar(request: Request, call_next):
        r = await call_next(request)
        r.headers["Content-Security-Policy"] = CSP
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Referrer-Policy"] = "no-referrer"
        r.headers["X-Frame-Options"] = "DENY"
        r.headers["Cache-Control"] = "no-store"
        return r

    @app.api_route("/saglik", methods=["GET", "HEAD"])
    def health():
        return {"durum": "ok", "surum": __version__}

    return app
