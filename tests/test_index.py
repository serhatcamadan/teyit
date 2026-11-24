"""TEYIT · test_index.py — chain inference, chunking, RRF, embedder (no database)          v1 · 2026-11-24"""
from __future__ import annotations

import json
import math

from eval.retrieval import scores, to_disclosures
from teyit.chain import chain_accuracy, infer_chains
from teyit.chunking import MAX_CHARS, chunk_disclosure
from teyit.embed import HashEmbedder
from teyit.form_parser import FormDisclosure, read_synthetic_html
from teyit.store import rrf
from teyit.synthetic import KOK


def _jsonl(p):
    return [json.loads(s) for s in p.read_text("utf-8").splitlines()]


def _meta(b):
    return {"id": b["id"], "company_code": b["sirket_kodu"], "form_type": b["tur"],
            "is_update": b["bayraklar"]["guncelleme"], "is_correction": b["bayraklar"]["duzeltme"]}


def test_chain_inference_matches_labels_without_reading_them():
    """T2: label-free rule = labels on the synthetic corpus (150/150 roots, 10/10 corrections, 0 spurious)."""
    k = _jsonl(KOK / "data/synthetic/corpus.jsonl")
    e = {x["id"]: x for x in _jsonl(KOK / "data/synthetic/labels.jsonl")}
    acc = chain_accuracy(infer_chains([_meta(b) for b in k]), e)
    assert acc == {"root_correct": 150, "root_total": 150, "invalidation_correct": 10, "invalidation_total": 10,
                   "invalidation_spurious": 0}


def test_chain_known_limitation_interleaved_chains():
    """Two chains of the same company+type interleave → the update attaches to the LATEST one (documented risk)."""
    m = [{"id": 1, "company_code": "X", "form_type": "sermaye", "is_update": False, "is_correction": False},
         {"id": 2, "company_code": "X", "form_type": "sermaye", "is_update": False, "is_correction": False},
         {"id": 3, "company_code": "X", "form_type": "sermaye", "is_update": True, "is_correction": False}]
    assert infer_chains(m)[3].root == 2          # even if, in reality, 3 updated chain 1


def test_oda_never_chains_and_correction_invalidates_previous():
    m = [{"id": 1, "company_code": "X", "form_type": "oda_genel", "is_update": False, "is_correction": False},
         {"id": 2, "company_code": "X", "form_type": "oda_genel", "is_update": True, "is_correction": False},
         {"id": 3, "company_code": "Y", "form_type": "kar_payi", "is_update": False, "is_correction": False},
         {"id": 4, "company_code": "Y", "form_type": "kar_payi", "is_update": False, "is_correction": True}]
    links = infer_chains(m)
    assert links[2].root == 2 and links[4].invalidates == 3 and links[4].root == 3


def test_chunks_have_context_ids_and_no_flags():
    korpus = _jsonl(KOK / "data/synthetic/corpus.jsonl")
    b = next(x for x in korpus if x["tablo"])                    # buyback updates: flags + table, no other fields
    ch = chunk_disclosure(read_synthetic_html(b["html"]), b["sirket_adi"], b["konu"], b["yayin"])
    assert [c.chunk_id for c in ch] == [f"{b['id']}:table0"]     # flags alone never make a form chunk
    f = next(x for x in korpus if x["alanlar"] and x["aciklama"])
    assert [c.kind for c in chunk_disclosure(read_synthetic_html(f["html"]), f["sirket_adi"], f["konu"],
                                             f["yayin"])] == ["form", "text"]
    assert all(c.content.startswith(f"{b['sirket_adi']} · {b['konu']} · {b['yayin'][:10]}") for c in ch)
    assert not any("Güncelleme mi?" in c.content for c in ch)


def test_text_windows_respect_sentence_and_size():
    uzun = " ".join(f"Cümle {i} biraz uzun bir açıklama içeriyor ve tutarı {i}.000 TL'dir." for i in range(40))
    ch = chunk_disclosure(FormDisclosure(7, "oda_genel", aciklama=uzun), "Şirket A.Ş.", "Konu", "2026-01-01T10:00")
    govde = [c.content.split("\n", 1)[1] for c in ch]
    assert len(ch) > 2 and all(len(g) <= MAX_CHARS for g in govde)
    assert " ".join(govde) == uzun.strip()                                  # nothing lost, nothing duplicated


def test_rrf_uses_ranks_not_scores_and_is_deterministic():
    bm25 = [("a", -12.0), ("b", -3.0)]                                       # negative BM25
    vec = [("b", 0.1), ("c", 0.2)]                                           # cosine distance
    r = rrf(bm25, vec)
    assert [x for x, _ in r] == ["b", "a", "c"]                              # b is in both lists
    assert rrf([("x", 1), ("y", 1)], [("y", 1), ("x", 1)])[0][0] == "x"      # tie broken by id


def test_retrieval_metrics():
    ranked = to_disclosures([("5:text0", 1), ("5:form0", 1), ("9:text0", 1), ("7:text1", 1)])
    assert ranked == [5, 9, 7]
    s = scores(ranked, {9, 7})
    assert s["recall@1"] == 0.0 and s["recall@3"] == 1.0 and s["mrr"] == 0.5


def test_hash_embedder_deterministic_normalized():
    e = HashEmbedder()
    a, b = e.embed_query("geri alım"), e.embed_documents(["geri alım"])[0]
    assert a == b and len(a) == 1024 and math.isclose(sum(x * x for x in a), 1.0, rel_tol=1e-9)
