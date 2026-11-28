"""TEYİT · ingest.py — korpus → olaylar + zincir + parçalar + embedding → Postgres      v1 · 2026-11-24
🧪 make ingest METHOD=A+C EMBEDDER=qwen          (A+C model çağrılarını önbellekten okur; --offline ağı yasaklar)

Tek işlem (transaction): ya hepsi yazılır ya hiçbiri. Idempotent: bildirim başına olaylar ve parçalar "sil + ekle",
bildirimler upsert → aynı girdiyle ikinci koşu aynı satırları üretir (testli: satır sayısı ve içerik özeti değişmez).
Zincir ETİKETSİZ çıkarılır (teyit/chain.py). Bayrak "olayları" olay tablosuna değil bildirim satırına yazılır.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .chain import infer_chains
from .chunking import chunk_disclosure
from .embed import get_embedder
from .extract import hybrid
from .form_parser import parse, read_synthetic_html
from .injection import scan
from .synthetic import plain_text

KOK = Path(__file__).resolve().parents[1]
CORPORA = {"main": KOK / "data/synthetic", "hard": KOK / "data/synthetic/hard"}
ODA_TUR = {"kar_payi_odada": "kar_payi"}            # ÖDA ile duyurulan kar payı → kar payı olayı (ADR-0002)


def _online_client(method: str):
    """Extraction client (live calls, cache written). Lives here, not in eval/: the API image ships no eval code."""
    from .backends.openai_compat import ChatClient, config_B, config_C
    ob = KOK / "data/llm_cache"
    return ChatClient(config_B(ob / "B") if "B" in method else config_C(ob / "C"))


def _offline_client(method: str):
    import httpx

    from .backends.openai_compat import ChatClient, config_B, config_C
    misses: list[str] = []

    def yasak(req):
        misses.append(req.url.path)
        raise httpx.ConnectError("offline: cache miss")
    ob = KOK / "data/llm_cache"
    a = config_B(ob / "B") if "B" in method else config_C(ob / "C")
    a.anahtar = a.anahtar or "offline"
    c = ChatClient(a, httpx.Client(transport=httpx.MockTransport(yasak)))
    c.offline_misses = misses
    return c


def build(corpus: Path, method: str = "A", client=None) -> list[dict]:
    """Veritabanından bağımsız ara çıktı: bildirim satırı + olaylar + parçalar (embedding hariç)."""
    kayitlar = []
    for b in (json.loads(s) for s in (corpus / "corpus.jsonl").read_text("utf-8").splitlines()):
        f = read_synthetic_html(b["html"])
        if method == "A":
            tur, olaylar = parse(f)
        else:
            r = hybrid(f, client, method)
            tur, olaylar = r.olay_turu, r.olaylar
        kayitlar.append({"b": b, "f": f, "tur": ODA_TUR.get(tur, tur),
                         "events": [e for e in olaylar if e.konum != "bayrak"],
                         "taint": scan(plain_text_of(b))})
    links = infer_chains([{"id": k["b"]["id"], "company_code": k["b"]["sirket_kodu"], "form_type": k["b"]["tur"],
                           "is_update": k["b"]["bayraklar"]["guncelleme"],
                           "is_correction": k["b"]["bayraklar"]["duzeltme"]} for k in kayitlar])
    for k in kayitlar:
        b, link = k["b"], links[k["b"]["id"]]
        k["row"] = {"id": b["id"], "company_code": b["sirket_kodu"], "company_name": b["sirket_adi"],
                    "form_type": b["tur"], "subject": b["konu"], "published_at": b["yayin"],
                    "is_update": b["bayraklar"]["guncelleme"], "is_correction": b["bayraklar"]["duzeltme"],
                    "is_deferred": b["bayraklar"]["ertelenmis"], "event_type": k["tur"], "chain_root": link.root,
                    "version_type": link.version_type, "invalidates": link.invalidates, "tainted": k["taint"],
                    "corpus": "synthetic"}
        k["chunks"] = chunk_disclosure(k["f"], b["sirket_adi"], b["konu"], b["yayin"])
    return kayitlar


def plain_text_of(b: dict) -> str:
    return b.get("metin") or plain_text(b)


def load(conn, kayitlar: list[dict], embedder) -> dict:
    from .store import counts, replace_chunks, replace_events, upsert_disclosure
    once = counts(conn)
    tum = [c for k in kayitlar for c in k["chunks"]]
    vektorler = embedder.embed_documents([c.content for c in tum])
    vmap = {c.chunk_id: v for c, v in zip(tum, vektorler, strict=True)}
    with conn.transaction():
        for k in sorted(kayitlar, key=lambda x: x["row"]["id"]):
            upsert_disclosure(conn, k["row"])
        for k in kayitlar:
            replace_events(conn, k["row"]["id"], k["events"])
            replace_chunks(conn, k["row"]["id"], k["chunks"], [vmap[c.chunk_id] for c in k["chunks"]], embedder.name)
    sonra = counts(conn)
    ozet = conn.execute("""SELECT md5(string_agg(disclosure_id || field || row_idx || value || unit, '|'
                                   ORDER BY disclosure_id, field, row_idx)) FROM events""").fetchone()[0]
    from .store import vector_digest
    return {"before": once, "after": sonra, "events_digest": ozet, "vector_digest": vector_digest(conn)}


def main() -> int:
    from .store import apply_schema, connect, reset
    p = argparse.ArgumentParser()
    p.add_argument("--corpus", default="main", choices=list(CORPORA))
    p.add_argument("--method", default="A", choices=["A", "A+B", "A+C"])
    p.add_argument("--embedder", default="hash", choices=["hash", "qwen"])
    p.add_argument("--offline", action="store_true", help="model cevapları yalnızca önbellekten (ağ yasak)")
    p.add_argument("--reset", action="store_true", help="yüklemeden önce tabloları boşalt (golden ölçümü: yalnızca main)")
    g = p.parse_args()
    client = None
    if g.method != "A":
        client = _offline_client(g.method) if g.offline else _online_client(g.method)
    kayitlar = build(CORPORA[g.corpus], g.method, client)
    if getattr(client, "offline_misses", None):              # a miss silently falls back to [A] → refuse to load
        raise SystemExit(f"STOP: {len(client.offline_misses)} extraction calls missing from the cache "
                         f"(data/llm_cache/{'B' if 'B' in g.method else 'C'}) → nothing loaded")
    conn = connect()
    apply_schema(conn)
    if g.reset:
        reset(conn)
    r = load(conn, kayitlar, get_embedder(g.embedder))
    print(f"{g.corpus}/{g.method}/{g.embedder}: {r['before']} → {r['after']} · olay özeti {r['events_digest'][:12]} · vektör özeti {r['vector_digest']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

