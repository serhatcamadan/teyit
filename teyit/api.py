"""TEYİT · api.py — HTTP layer                                              v1.2 · 2026-11-27
v1.2: the embedding model is loaded once even when a later start-up step fails; start-up errors go to the container
      log (VPS: PermissionError on the audit log of a root-owned bind mount → logs are a named volume now).
v1.1: /saglik has no side effects (never loads the model); the context is warmed up in a background thread at
      start-up; "hazir" tells readiness (data loaded) apart from liveness (HTTP 200). Found in 11a: api unhealthy.
Protection (from Kalkan api.py v1.2): per-IP sliding-window rate limit, work queue (1 running + bounded waiting, else
503), security headers (CSP self only, nosniff, no-referrer, DENY, no-store), trusted-proxy XFF rule (last element).
Step 11 adds:
  POST /sor          {"soru": "..."} → answer + its sources (metadata) + notes; the pipeline of Steps 8–10 unchanged
  GET  /kaynak/{id}  a source disclosure (synthetic corpus only: TEYIT_KAYNAK_METNI=1)
  GET  /saglik       version, database, model mode, budget left
  GET  /             one-page Turkish UI (teyit/static; no inline script → CSP 'self')
Daily budget: model spend is summed per UTC day; above TEYIT_GUNLUK_USD the pipeline runs WITHOUT the model
(advice rules + source list only) until midnight UTC — never an error, never an unbounded bill.
Privacy: the LLM cache shipped with the image is read, never written (a user's question is not stored anywhere);
the audit log is text-free (audit.py).
🧪 uvicorn teyit.api:create_app --factory --host 127.0.0.1 --port 8001
"""
from __future__ import annotations

import os
import sys
import threading
import time
from collections import defaultdict, deque

from fastapi import Request  # module level: FastAPI resolves string annotations against module globals
from pydantic import BaseModel, Field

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


class DailyBudget:
    """Model spend per UTC day. Over the cap → callers run without the model until the day changes."""

    def __init__(self, usd: float, clock=time.time):
        self.cap, self.clock, self.day, self.spent = usd, clock, None, 0.0
        self.lock = threading.Lock()

    def _roll(self) -> None:
        d = time.strftime("%Y-%m-%d", time.gmtime(self.clock()))
        if d != self.day:
            self.day, self.spent = d, 0.0

    def allow(self) -> bool:
        with self.lock:
            self._roll()
            return self.spent < self.cap

    def add(self, usd: float) -> None:
        with self.lock:
            self._roll()
            self.spent += usd

    def left(self) -> float:
        with self.lock:
            self._roll()
            return round(max(0.0, self.cap - self.spent), 4)


class Soru(BaseModel):
    """Request body. 2000 characters is the hard body cap; the pipeline refuses > 500 after normalisation."""
    soru: str = Field(min_length=3, max_length=2000)


STATUS = {"initial": "ilk", "update": "guncelleme", "correction": "duzeltme"}


def source_list(conn, ids: list[int]) -> list[dict]:
    from .store import disclosure_meta
    m = disclosure_meta(conn, ids)
    return [{"id": i, "sirket": m[i]["company_name"], "kod": m[i]["company_code"], "konu": m[i]["subject"],
             "tarih": f"{m[i]['published_at']:%d.%m.%Y}",
             "durum": "gecersiz" if m[i]["invalidated_by"] else STATUS.get(m[i]["version_type"], "ilk"),
             "duzelten": m[i]["invalidated_by"], "daha_yeni": m[i]["newer"],
             "uyari": bool(m[i]["tainted"])} for i in ids if i in m]


def create_app(context=None, budget: DailyBudget | None = None):
    """context: a ready teyit.qa.Context (tests). None → built lazily from the environment on first use."""
    from pathlib import Path

    from fastapi import FastAPI, HTTPException
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    from .qa import MAX_QUESTION_CHARS

    static = Path(__file__).parent / "static"
    app = FastAPI(title="Teyit", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.vekil = os.environ.get("TEYIT_GUVENILIR_VEKIL", "0") == "1"
    app.state.limit = RateLimiter(int(os.environ.get("TEYIT_LIMIT_DAKIKA", "6")),
                                  int(os.environ.get("TEYIT_LIMIT_GUN", "100")))
    app.state.queue = WorkQueue(int(os.environ.get("TEYIT_KUYRUK", "4")))
    app.state.budget = budget or DailyBudget(float(os.environ.get("TEYIT_GUNLUK_USD", "0.50")))
    app.state.ctx = context
    app.state.emb = None
    app.state.ctx_lock = threading.Lock()
    app.state.source_text = os.environ.get("TEYIT_KAYNAK_METNI", "1") == "1"
    app.mount("/static", StaticFiles(directory=static), name="static")

    def ctx():
        with app.state.ctx_lock:
            if app.state.ctx is None:
                from .audit import Auditor
                from .embed import get_embedder
                from .qa import Context, check_embedder, make_client
                from .store import connect
                conn = connect()
                if app.state.emb is None:                               # load the model ONCE, even if a later
                    app.state.emb = get_embedder(os.environ.get("TEYIT_EMBEDDER", "qwen"))   # step fails and retries
                emb = app.state.emb
                try:
                    check_embedder(conn, emb)
                except SystemExit as e:                                 # CLI-style exit must not kill a worker
                    raise RuntimeError(str(e)) from None
                client = make_client("C", cache_write=False) if os.environ.get("OPENAI_API_KEY") else None
                yol = os.environ.get("TEYIT_DENETIM_YOL")
                app.state.ctx = Context(conn, emb, client, auditor=Auditor(Path(yol)) if yol else None)
            c = app.state.ctx
            if getattr(c.conn, "closed", False):                       # database restarted → reconnect once
                from .store import connect
                c.conn = connect()
            return c

    @app.middleware("http")
    async def basliklar(request: Request, call_next):
        r = await call_next(request)
        r.headers["Content-Security-Policy"] = CSP
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Referrer-Policy"] = "no-referrer"
        r.headers["X-Frame-Options"] = "DENY"
        r.headers["Cache-Control"] = "no-store"
        return r

    @app.api_route("/", methods=["GET", "HEAD"])
    def index():
        return FileResponse(static / "index.html")

    def warm_up():
        """Load the embedding model + connect in the background at start-up, so neither the first visitor nor the
        health check pays for it (Step 11a: the first /saglik built the context and timed out the healthcheck)."""
        while app.state.ctx is None:                                    # e.g. empty DB before `make app-ingest`
            try:
                ctx()
                app.state.warm_error = None
            except Exception as e:                                      # noqa: BLE001 — retry until it works
                if app.state.warm_error != type(e).__name__:            # container log, once per new error;
                    print(f"teyit: başlatma hatası {type(e).__name__}: {e}", file=sys.stderr, flush=True)  # no user data
                app.state.warm_error = type(e).__name__
                time.sleep(10)

    app.state.warm_error = "baslatiliyor"
    if context is None and os.environ.get("TEYIT_ISINMA", "1") == "1":
        threading.Thread(target=warm_up, daemon=True).start()

    @app.api_route("/saglik", methods=["GET", "HEAD"])
    def health():
        """Liveness + readiness WITHOUT side effects: never builds the context, never loads a model."""
        out = {"durum": "ok", "surum": __version__, "butce_kalan_usd": app.state.budget.left(),
               "hazir": False, "veritabani": None, "model": None}
        c = app.state.ctx
        if c is None:
            out["neden"] = app.state.warm_error
            return out
        try:
            n = c.conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
            out.update(hazir=n > 0, veritabani="ok", parca=n, model="gpt" if c.client is not None else "yok")
            if n == 0:
                out["neden"] = "veri_yok (make app-ingest)"
        except Exception as e:                                          # noqa: BLE001 — health reports, never raises
            out.update(veritabani=type(e).__name__, neden="veritabani")
        return out

    @app.post("/sor")
    def sor(body: Soru, request: Request):
        ok, wait = app.state.limit.allow(client_ip(request, app.state.vekil))
        if not ok:
            raise HTTPException(429, f"Çok fazla istek; {wait} sn sonra tekrar deneyin.",
                                headers={"Retry-After": str(wait)})
        from .qa import ask
        with app.state.queue as q:
            if not q.wait(30):
                raise HTTPException(503, "Sistem şu an meşgul, lütfen birazdan tekrar deneyin.")
            try:
                c = ctx()
                client = c.client
                if client is not None and not app.state.budget.allow():
                    c.client = None                                     # over budget: this request runs without model
                try:
                    a = ask(c, body.soru)
                finally:
                    c.client = client
                app.state.budget.add(a.usd)
                kaynaklar = source_list(c.conn, a.sources)
            finally:
                q.release()
        return {"cevap": a.text, "yol": a.route, "sebep": a.reason, "cevapsiz": a.abstain,
                "kaynaklar": kaynaklar, "sure_ms": a.local_ms + a.model_ms, "veri": "sentetik",
                "uzunluk_siniri": MAX_QUESTION_CHARS}

    @app.get("/kaynak/{did}")
    def kaynak(did: int):
        if not app.state.source_text:
            raise HTTPException(404, "Kaynak metni bu kurulumda gösterilmiyor.")
        from .answer import strip_injected
        from .store import disclosure_texts
        c = ctx()
        meta = source_list(c.conn, [did])
        if not meta:
            raise HTTPException(404, "Böyle bir bildirim yok.")
        text, codes = strip_injected(disclosure_texts(c.conn, [did]).get(did, ""))
        return {**meta[0], "metin": text, "cikarilan_kaliplar": codes}

    return app
