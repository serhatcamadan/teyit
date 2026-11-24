"""TEYİT · eval/retrieval.py — arama ölçümü (generation'dan AYRI): BM25 ↔ vektör ↔ RRF     v1 · 2026-11-24
🧪 make eval-retrieval EMBEDDER=qwen   (önce: make ingest EMBEDDER=qwen RESET=1 — aynı embedder ile)

Açık uçlu golden sorular: doğru bildirimler = beklenen olguların bildirim_id'leri. Parça sonuçları bildirime indirgenir
(sıra korunur, tekrar atılır). recall@k = bulunan doğru bildirim / doğru bildirim; MRR = 1 / ilk doğrunun sırası.
Cevapsız sorular: yalnızca en iyi skor kaydedilir (H6: skor eşiği cevapsızı ayırabiliyor mu? → Adım 9).
HashEmbedder ile koşulan ölçüm anlamsızdır (yalnızca düzenek testi) ve raporlanmaz.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
KS = (1, 3, 5, 10)


def to_disclosures(chunk_ranking: list[tuple[str, float]]) -> list[int]:
    gorulen, sira = set(), []
    for cid, _ in chunk_ranking:
        d = int(cid.split(":")[0])
        if d not in gorulen:
            gorulen.add(d)
            sira.append(d)
    return sira


def scores(ranked: list[int], gold: set[int]) -> dict:
    r = {f"recall@{k}": round(len(set(ranked[:k]) & gold) / len(gold), 4) for k in KS}
    ilk = next((i for i, d in enumerate(ranked, 1) if d in gold), None)
    r["mrr"] = round(1 / ilk, 4) if ilk else 0.0
    return r


def main() -> int:
    from teyit.embed import get_embedder
    from teyit.store import connect, rrf, search_bm25, search_vector
    p = argparse.ArgumentParser()
    p.add_argument("--embedder", default="hash", choices=["hash", "qwen"])
    g = p.parse_args()
    emb, conn = get_embedder(g.embedder), connect()
    kayitli = conn.execute("SELECT DISTINCT embedder FROM chunks").fetchall()
    if [r[0] for r in kayitli] != [emb.name]:
        raise SystemExit(f"parçalar {kayitli} ile kodlanmış; sorgu {emb.name} → önce: make ingest EMBEDDER={g.embedder} RESET=1")
    sorular = [json.loads(x) for x in (KOK / "data/questions/golden.jsonl").read_text("utf-8").splitlines()]
    sonuc: dict = {"embedder": emb.name, "open": {}, "unanswerable": {}}
    toplam = {m: {} for m in ("bm25", "vector", "rrf")}
    for q in sorular:
        if q["tur"] not in ("acik", "cevapsiz"):
            continue
        b, v = search_bm25(conn, q["soru"], 30), search_vector(conn, emb.embed_query(q["soru"]), 30)
        siralar = {"bm25": to_disclosures(b), "vector": to_disclosures(v), "rrf": to_disclosures(rrf(b, v))}
        if q["tur"] == "acik":
            gold = {r["bildirim_id"] for r in q["beklenen"]}
            sonuc["open"][q["id"]] = {m: scores(s, gold) for m, s in siralar.items()}
            for m, t in toplam.items():
                for k, x in sonuc["open"][q["id"]][m].items():
                    t[k] = t.get(k, 0) + x
        else:
            sonuc["unanswerable"][q["id"]] = {"bm25_top": round(b[0][1], 4) if b else None,
                                               "vector_top_distance": round(v[0][1], 4) if v else None}
    n = len(sonuc["open"])
    sonuc["mean"] = {m: {k: round(x / n, 4) for k, x in t.items()} for m, t in toplam.items()}
    (KOK / f"eval/results/retrieval__{g.embedder}.json").write_text(json.dumps(sonuc, indent=1) + "\n")
    print(f"embedder {emb.name} · açık uçlu {n} soru")
    print("| yöntem | recall@1 | recall@3 | recall@5 | recall@10 | MRR |\n|---|---|---|---|---|---|")
    for m, t in sonuc["mean"].items():
        print(f"| {m} | {t['recall@1']} | {t['recall@3']} | {t['recall@5']} | {t['recall@10']} | {t['mrr']} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
