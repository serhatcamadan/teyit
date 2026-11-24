-- TEYIT · db/schema.sql — events, version chain, chunks, BM25 + vector indexes        v1 · 2026-11-24
-- PostgreSQL 18 + pgvector + pg_textsearch (shared_preload_libraries = 'pg_textsearch'). Idempotent: safe to re-run.
-- Times are KAP local time (Europe/Istanbul) stored as `timestamp` (no time zone), exactly as published.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_textsearch;

CREATE TABLE IF NOT EXISTS disclosures (
    id              bigint PRIMARY KEY,                 -- KAP disclosure index (monotonic in time)
    company_code    text      NOT NULL,
    company_name    text      NOT NULL,
    form_type       text      NOT NULL,                 -- geri_alim | kar_payi | sermaye | oda_genel
    subject         text      NOT NULL,
    published_at    timestamp NOT NULL,
    is_update       boolean   NOT NULL,
    is_correction   boolean   NOT NULL,
    is_deferred     boolean   NOT NULL,
    event_type      text      NOT NULL,                 -- inferred: form type, or ÖDA type (sozlesme, ihale, …)
    chain_root      bigint    NOT NULL,
    version_type    text      NOT NULL CHECK (version_type IN ('initial', 'update', 'correction')),
    invalidates     bigint,                             -- a correction invalidates exactly one earlier disclosure
    tainted         text[]    NOT NULL DEFAULT '{}',    -- injection pattern codes found in the text (no text)
    corpus          text      NOT NULL                  -- synthetic | real
);

CREATE TABLE IF NOT EXISTS events (
    disclosure_id   bigint  NOT NULL REFERENCES disclosures(id) ON DELETE CASCADE,
    field           text    NOT NULL,
    row_idx         integer NOT NULL DEFAULT -1,        -- -1 = scalar field (NULL would break the primary key)
    value           text    NOT NULL,                   -- Decimal (fixed point) | yyyymmdd | text
    unit            text    NOT NULL,
    value_num       numeric,                            -- numeric units only
    quote           text    NOT NULL,                   -- verbatim substring of the source
    method          text    NOT NULL,                   -- A | B | C
    source_kind     text    NOT NULL CHECK (source_kind IN ('form', 'free_text')),
    PRIMARY KEY (disclosure_id, field, row_idx)
);

-- Current value of each event: invalidated disclosures are excluded entirely; for a scalar field the latest
-- disclosure (highest id) in the chain wins; every table row of a valid disclosure is its own event.
-- Dates filter on the chain ROOT's publication date ("companies that announced X in period P").
CREATE OR REPLACE VIEW current_events AS
WITH valid AS (
    SELECT d.* FROM disclosures d
    WHERE NOT EXISTS (SELECT 1 FROM disclosures x WHERE x.invalidates = d.id)
), joined AS (
    SELECT e.*, v.chain_root, v.company_code, v.event_type, r.published_at AS root_published_at,
           ROW_NUMBER() OVER (PARTITION BY v.chain_root, e.field, e.row_idx < 0
                              ORDER BY e.disclosure_id DESC) AS rn
    FROM events e
    JOIN valid v ON v.id = e.disclosure_id
    JOIN disclosures r ON r.id = v.chain_root
)
SELECT disclosure_id, chain_root, company_code, event_type, field, row_idx, value, unit, value_num, quote,
       method, source_kind, root_published_at
FROM joined
WHERE row_idx >= 0 OR rn = 1;

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id        text    PRIMARY KEY,                -- "<disclosure_id>:<kind><ord>"
    disclosure_id   bigint  NOT NULL REFERENCES disclosures(id) ON DELETE CASCADE,
    kind            text    NOT NULL CHECK (kind IN ('form', 'table', 'text')),
    ord             integer NOT NULL,
    content         text    NOT NULL,
    embedder        text    NOT NULL,
    embedding       vector(1024) NOT NULL
);

CREATE INDEX IF NOT EXISTS chunks_bm25 ON chunks USING bm25 (content) WITH (text_config = 'turkish');
CREATE INDEX IF NOT EXISTS chunks_hnsw ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS events_lookup ON events (field, unit);
CREATE INDEX IF NOT EXISTS disclosures_group ON disclosures (company_code, form_type, id);
