"""TEYIT · test_db.py — integration tests on a REAL Postgres 18 + pgvector + pg_textsearch     v1 · 2026-11-24
Runs only when TEYIT_TEST_DB_URL is set (make test-db). It TRUNCATEs tables → never point it at your working DB.
"""
from __future__ import annotations

import json
import os

import pytest

URL = os.environ.get("TEYIT_TEST_DB_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEYIT_TEST_DB_URL not set (make test-db)")


@pytest.fixture(scope="module")
def loaded():
    from teyit.embed import HashEmbedder
    from teyit.ingest import CORPORA, build, load
    from teyit.store import apply_schema, connect, reset
    conn = connect(URL)
    apply_schema(conn)
    reset(conn)
    kayitlar = build(CORPORA["main"], "A")
    first = load(conn, kayitlar, HashEmbedder())
    yield conn, kayitlar, first
    conn.close()


def test_load_counts(loaded):
    _, _, r = loaded
    assert r["after"] == {"disclosures": 150, "events": 597, "chunks": 179}


def test_reload_is_idempotent(loaded):
    """T3: second load — same counts, same content digest."""
    from teyit.embed import HashEmbedder
    from teyit.ingest import load
    conn, kayitlar, first = loaded
    second = load(conn, kayitlar, HashEmbedder())
    assert second["before"] == second["after"] == first["after"]
    assert second["events_digest"] == first["events_digest"]


def test_failed_load_is_atomic(loaded):
    """A failure in the middle of a load leaves the database exactly as it was."""
    from teyit.embed import HashEmbedder
    from teyit.ingest import load
    from teyit.store import counts
    conn, kayitlar, first = loaded
    bozuk = [dict(k) for k in kayitlar]
    bozuk[100] = {**bozuk[100], "row": {**bozuk[100]["row"], "version_type": "INVALID"}}   # violates CHECK
    with pytest.raises(Exception):  # noqa: B017 — psycopg.errors.CheckViolation
        load(conn, bozuk, HashEmbedder())
    assert counts(conn) == first["after"]


def test_events_view_matches_oracle_17_of_20(loaded):
    """T4: [A] events + label-free chains + SQL = oracle on 17/20; the 3 misses need counterparty names (LLM)."""
    from eval.structured import compare
    from teyit.store import get_events
    conn, _, _ = loaded
    from teyit.synthetic import KOK
    golden = [json.loads(x) for x in (KOK / "data/questions/golden.jsonl").read_text("utf-8").splitlines()]
    misses = {}
    for q in golden:
        if q["tur"] == "yapilandirilmis":
            c = compare(q["beklenen"], get_events(conn, q["spec"]))
            if c["missing"] or c["extra"]:
                misses[q["id"]] = (c["missing_fields"], c["extra"])
    assert misses == {"S17": (["karsi_taraf"], 0), "S18": (["karsi_taraf"], 0), "S20": (["karsi_taraf"], 0)}


def test_correction_excludes_invalidated_disclosure(loaded):
    conn, _, _ = loaded
    ids = {r[0] for r in conn.execute("SELECT DISTINCT disclosure_id FROM current_events").fetchall()}
    inval = {r[0] for r in conn.execute("SELECT invalidates FROM disclosures WHERE invalidates IS NOT NULL")}
    assert len(inval) == 10 and not ids & inval


def test_turkish_bm25(loaded):
    """T1: 'turkish' config — 'geri alım' finds buyback forms ('Geri Alıma …' → stem 'al'); no-match rows dropped."""
    from teyit.store import search_bm25
    conn, _, _ = loaded
    top = search_bm25(conn, "geri alım azami tutar", 5)
    tur = {r[0] for r in conn.execute("SELECT form_type FROM disclosures WHERE id = ANY(%s)",
                                       ([int(c.split(':')[0]) for c, _ in top],))}
    assert tur == {"geri_alim"} and all(s < 0 for _, s in top)
    assert search_bm25(conn, "qzxwv", 5) == []


def test_hybrid_search_returns_chunk_ids(loaded):
    from teyit.embed import HashEmbedder
    from teyit.store import search_hybrid
    conn, _, _ = loaded
    r = search_hybrid(conn, "Hirvan Kimya Mavikaya ihale", HashEmbedder().embed_query("Hirvan Kimya Mavikaya ihale"))
    assert {c.split(":")[0] for c, _ in r[:2]} == {"9000071", "9000076"}
