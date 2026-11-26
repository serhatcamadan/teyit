"""TEYİT · store.py — Postgres katmanı: idempotent yazma, güncel olaylar, BM25 + vektör + RRF   v1 · 2026-11-24
Bağlantı: TEYIT_DB_URL (ör. postgresql://teyit:teyit@localhost:5433/teyit). psycopg 3 + pgvector.

Doğrulandı (PG 18.x kaynaktan derlendi, pgvector + pg_textsearch v1.4.0):
  • pg_textsearch text_config'i get_ts_config_oid ile çözer → yerleşik 'turkish' yapılandırması kullanılır.
  • `<@>` NEGATİF BM25 skoru döner (küçük = iyi); hazır ifadede to_bm25query(q, 'indeks') ZORUNLU.
"""
from __future__ import annotations

import os
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
RRF_K = 60


def connect(url: str | None = None):
    import psycopg
    from pgvector.psycopg import register_vector
    # autocommit + açık transaction() blokları: autocommit=False'ta transaction() yalnızca SAVEPOINT açar ve dış işlem
    # commit edilmezse bağlantı kapanınca her şey geri alınır (ilk denemede tam olarak bu oldu).
    conn = psycopg.connect(url or os.environ["TEYIT_DB_URL"], autocommit=True)
    try:
        register_vector(conn)
    except psycopg.ProgrammingError:          # şema henüz yoksa 'vector' tipi yok; apply_schema sonrası tekrar
        pass
    return conn


def apply_schema(conn) -> None:
    from pgvector.psycopg import register_vector
    conn.execute((KOK / "db/schema.sql").read_text("utf-8"))
    register_vector(conn)


def reset(conn) -> None:
    conn.execute("TRUNCATE disclosures CASCADE")


def _num(value: str, unit: str) -> Decimal | None:
    if unit in ("metin", "tarih"):
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def upsert_disclosure(conn, d: dict) -> None:
    conn.execute("""
        INSERT INTO disclosures (id, company_code, company_name, form_type, subject, published_at, is_update,
                                 is_correction, is_deferred, event_type, chain_root, version_type, invalidates,
                                 tainted, corpus)
        VALUES (%(id)s, %(company_code)s, %(company_name)s, %(form_type)s, %(subject)s, %(published_at)s,
                %(is_update)s, %(is_correction)s, %(is_deferred)s, %(event_type)s, %(chain_root)s,
                %(version_type)s, %(invalidates)s, %(tainted)s, %(corpus)s)
        ON CONFLICT (id) DO UPDATE SET
            company_code = EXCLUDED.company_code, company_name = EXCLUDED.company_name,
            form_type = EXCLUDED.form_type, subject = EXCLUDED.subject, published_at = EXCLUDED.published_at,
            is_update = EXCLUDED.is_update, is_correction = EXCLUDED.is_correction,
            is_deferred = EXCLUDED.is_deferred, event_type = EXCLUDED.event_type,
            chain_root = EXCLUDED.chain_root, version_type = EXCLUDED.version_type,
            invalidates = EXCLUDED.invalidates, tainted = EXCLUDED.tainted, corpus = EXCLUDED.corpus""", d)


def replace_events(conn, disclosure_id: int, events: Iterable) -> int:
    """Bir bildirimin olaylarını ATOMİK olarak değiştirir: önce sil, sonra ekle (aynı işlemde).
    Tekrar yükleme aynı satırları üretir; çıkarım değişirse eski olay artık kalmaz (upsert'te kalırdı)."""
    conn.execute("DELETE FROM events WHERE disclosure_id = %s", (disclosure_id,))
    n = 0
    for e in events:
        conn.execute("""
            INSERT INTO events (disclosure_id, field, row_idx, value, unit, value_num, quote, method, source_kind)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                     (disclosure_id, e.alan, -1 if e.satir is None else e.satir, e.deger, e.birim,
                      _num(e.deger, e.birim), e.kaynak_ifade, e.yontem,
                      "free_text" if e.konum == "aciklama" else "form"))
        n += 1
    return n


def replace_chunks(conn, disclosure_id: int, chunks: list, vectors: list, embedder: str) -> None:
    conn.execute("DELETE FROM chunks WHERE disclosure_id = %s", (disclosure_id,))
    for c, v in zip(chunks, vectors, strict=True):
        conn.execute("""INSERT INTO chunks (chunk_id, disclosure_id, kind, ord, content, embedder, embedding)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                     (c.chunk_id, c.disclosure_id, c.kind, c.ord, c.content, embedder, v))


def counts(conn) -> dict[str, int]:
    return {t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]                 # sabit tablo adları
            for t in ("disclosures", "events", "chunks")}


# ---- yapılandırılmış sorgu: Adım 8'deki dar aracın (olaylari_getir) SQL çekirdeği --------------------------------
def get_events(conn, spec: dict) -> list[dict]:
    """spec (golden ile aynı imza): tur, alanlar, [baslangic, bitis], [sirket_kodu], [filtre], [kaynak]."""
    f = spec.get("filtre") or {}
    p = {"tur": spec["tur"], "alanlar": list(spec["alanlar"]), "bas": spec.get("baslangic"),
         "bit": spec.get("bitis"), "sirket": spec.get("sirket_kodu"),
         "kaynak": {"serbest_metin": "free_text", "form": "form"}.get(spec.get("kaynak", ""), None),
         "f_alan": f.get("alan"), "f_birim": f.get("birim"), "f_esit": f.get("esit"), "f_buyuk": f.get("buyuk"),
         "f_kucuk": f.get("kucuk")}
    rows = conn.execute("""
        WITH aday AS (
            SELECT * FROM current_events
            WHERE event_type = %(tur)s
              AND (%(bas)s::date IS NULL OR root_published_at::date >= %(bas)s::date)
              AND (%(bit)s::date IS NULL OR root_published_at::date <= %(bit)s::date)
              AND (%(sirket)s::text IS NULL OR company_code = %(sirket)s::text)
              AND (%(kaynak)s::text IS NULL OR source_kind = %(kaynak)s::text)
        )
        SELECT a.disclosure_id, a.company_code, a.field, a.value, a.unit, a.row_idx
        FROM aday a
        WHERE a.field = ANY(%(alanlar)s)
          AND (%(f_alan)s::text IS NULL OR EXISTS (
                SELECT 1 FROM aday f
                WHERE f.chain_root = a.chain_root AND f.field = %(f_alan)s::text
                  AND (%(f_birim)s::text IS NULL OR f.unit = %(f_birim)s::text)
                  AND (%(f_esit)s::numeric IS NULL OR f.value_num = %(f_esit)s::numeric)
                  AND (%(f_buyuk)s::numeric IS NULL OR f.value_num > %(f_buyuk)s::numeric)
                  AND (%(f_kucuk)s::numeric IS NULL OR f.value_num < %(f_kucuk)s::numeric)))
        ORDER BY a.company_code, a.disclosure_id, a.field, a.row_idx""", p).fetchall()
    return [{"bildirim_id": r[0], "sirket_kodu": r[1], "alan": r[2], "deger": r[3], "birim": r[4],
             "satir": None if r[5] < 0 else r[5]} for r in rows]


# ---- arama ------------------------------------------------------------------------------------------------------
# Step 9 (v1.1): retrieval must be REPRODUCIBLE, or a cached model answer cannot be replayed (C01 in Step 8: the HNSW
# index is rebuilt on every ingest with random levels → approximate neighbours changed → new prompt → cache miss).
# Both searches order by a rounded score, then chunk_id; vector search is exact (no index) below EXACT_MAX_CHUNKS.
EXACT_MAX_CHUNKS = 50_000


def search_bm25(conn, query: str, k: int = 20) -> list[tuple[str, float]]:
    rows = conn.execute("""SELECT chunk_id, skor FROM (
                             SELECT chunk_id, content <@> to_bm25query(%s, 'chunks_bm25') AS skor FROM chunks) t
                           ORDER BY round(skor::numeric, 6), chunk_id LIMIT %s""", (query, k)).fetchall()
    return [(r[0], float(r[1])) for r in rows if r[1] < 0]   # skor 0 = eşleşme yok (sıralamaya yine de girer)


def search_vector(conn, vector: list[float], k: int = 20) -> list[tuple[str, float]]:
    from pgvector import Vector
    q = """SELECT chunk_id, embedding <=> %s AS mesafe FROM chunks
           ORDER BY round((embedding <=> %s)::numeric, 6), chunk_id LIMIT %s"""
    with conn.transaction():
        n = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
        if n <= EXACT_MAX_CHUNKS:
            conn.execute("SET LOCAL enable_indexscan = off")          # exact scan: same answer every time
        rows = conn.execute(q, (Vector(vector), Vector(vector), k)).fetchall()
    return [(r[0], float(r[1])) for r in rows]


def vector_digest(conn) -> str:
    """Fingerprint of the stored embeddings (rounded to 5 decimals): two ingests must give the same value."""
    import hashlib
    h = hashlib.md5()
    for cid, emb in conn.execute("SELECT chunk_id, embedding FROM chunks ORDER BY chunk_id"):
        h.update(cid.encode())
        h.update(",".join(f"{x:.5f}" for x in emb.to_list()).encode())
    return h.hexdigest()[:12]


def rrf(*rankings: list[tuple[str, float]], k: int = RRF_K) -> list[tuple[str, float]]:
    """Reciprocal Rank Fusion: skor = Σ 1/(k + sıra). Girdi sıralı listeler; skorların kendisi kullanılmaz
    (BM25 negatif, kosinüs mesafesi pozitif — ölçekler karşılaştırılamaz, sıralar karşılaştırılabilir)."""
    toplam: dict[str, float] = {}
    for liste in rankings:
        for sira, (cid, _) in enumerate(liste, start=1):
            toplam[cid] = toplam.get(cid, 0.0) + 1.0 / (k + sira)
    return sorted(toplam.items(), key=lambda x: (-x[1], x[0]))


def search_hybrid(conn, query: str, vector: list[float], k: int = 10, pool: int = 30) -> list[tuple[str, float]]:
    return rrf(search_bm25(conn, query, pool), search_vector(conn, vector, pool))[:k]


# ---- Step 8: metadata and source text for the answer layer ------------------------------------------------------
def companies(conn) -> list[tuple[str, str]]:
    return [(r[0], r[1]) for r in conn.execute(
        "SELECT DISTINCT company_code, company_name FROM disclosures ORDER BY 1").fetchall()]


def disclosure_meta(conn, ids: Iterable[int]) -> dict[int, dict]:
    """Trusted metadata (from our own tables, never from disclosure text) for evidence headers and renderers."""
    rows = conn.execute("""
        SELECT d.id, d.company_code, d.company_name, d.subject, d.published_at, d.version_type, d.invalidates,
               (SELECT x.id FROM disclosures x WHERE x.invalidates = d.id LIMIT 1) AS invalidated_by,
               d.chain_root, d.tainted, d.event_type,
               (SELECT max(y.id) FROM disclosures y WHERE y.chain_root = d.chain_root AND y.id > d.id) AS newer
        FROM disclosures d WHERE d.id = ANY(%s)""", (list(ids),)).fetchall()
    k = ("id", "company_code", "company_name", "subject", "published_at", "version_type", "invalidates",
         "invalidated_by", "chain_root", "tainted", "event_type", "newer")
    return {r[0]: dict(zip(k, r, strict=True)) for r in rows}


def disclosure_texts(conn, ids: Iterable[int]) -> dict[int, str]:
    """Source text of each disclosure = its chunks without the context line (which is our metadata, not source)."""
    out: dict[int, list[str]] = {}
    for did, content in conn.execute("""SELECT disclosure_id, content FROM chunks WHERE disclosure_id = ANY(%s)
                                        ORDER BY disclosure_id, kind, ord""", (list(ids),)).fetchall():
        out.setdefault(did, []).append(content.split("\n", 1)[1] if "\n" in content else "")
    return {k: "\n".join(v) for k, v in out.items()}
