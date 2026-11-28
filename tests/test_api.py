"""TEYIT · test_api.py — HTTP layer without a database (headers, limits, budget, static UI)        v1 · 2026-11-26"""
from __future__ import annotations

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from teyit.api import DailyBudget, create_app


class _NoDB:
    """A context whose database is unreachable: endpoints must fail closed, health must report it."""
    client = None

    @property
    def conn(self):
        raise ConnectionError("db down")


def test_index_and_security_headers():
    c = TestClient(create_app(context=_NoDB()))
    r = c.get("/")
    assert r.status_code == 200 and "TEYİT" in r.text and "<script>" not in r.text      # no inline script
    assert "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY" and r.headers["cache-control"] == "no-store"
    assert c.get("/static/app.js").status_code == 200


def test_health_reports_broken_db_without_raising():
    r = TestClient(create_app(context=_NoDB())).get("/saglik")
    assert r.status_code == 200 and r.json()["hazir"] is False and r.json()["neden"] == "veritabani"


def test_health_never_builds_the_context(monkeypatch):
    """11a regression: /saglik must not load the model or connect (that timed out the container healthcheck)."""
    monkeypatch.setenv("TEYIT_ISINMA", "0")
    app = create_app()
    d = TestClient(app).get("/saglik").json()
    assert d["hazir"] is False and d["neden"] == "baslatiliyor" and app.state.ctx is None


def test_validation_and_rate_limit(monkeypatch):
    monkeypatch.setenv("TEYIT_LIMIT_DAKIKA", "1")
    c = TestClient(create_app(context=_NoDB()), raise_server_exceptions=False)
    assert c.post("/sor", json={"soru": "x"}).status_code == 422                     # too short
    assert c.post("/sor", json={"soru": "a" * 2001}).status_code == 422              # body cap before any work
    assert c.post("/sor", json={"soru": "Velmora alınır mı?"}).status_code == 500    # 1st passes the limiter, db down
    r = c.post("/sor", json={"soru": "Velmora alınır mı?"})
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0


def test_daily_budget_rolls_over_at_utc_midnight():
    t = [0.0]
    b = DailyBudget(0.10, clock=lambda: t[0])
    b.add(0.08)
    assert b.allow() and b.left() == 0.02
    b.add(0.05)
    assert not b.allow() and b.left() == 0.0
    t[0] = 86400.0
    assert b.allow() and b.left() == 0.10
