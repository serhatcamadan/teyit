"""TEYİT · embed.py — embedding: Qwen3-Embedding-0.6B (gerçek) + HashEmbedder (test)   v1 · 2026-11-24

QwenEmbedder: sentence-transformers; SORGULAR prompt_name="query" ile, BELGELER promptsuz kodlanır (model kartının
önerisi); çıktı normalize → kosinüs = iç çarpım. Boyut 1024. İlk çalıştırmada model (~1,2 GB) Hugging Face'ten iner.
HashEmbedder: model gerektirmeyen, deterministik karakter 3-gram torbası (aynı boyut). YALNIZCA testler ve CI için —
anlam yakalamaz, ölçüm raporlarında kullanılmaz.
"""
from __future__ import annotations

import hashlib
import math
from typing import Protocol

DIM = 1024


class Embedder(Protocol):
    name: str
    dim: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class HashEmbedder:
    name, dim = "hash-3gram", DIM

    def _vec(self, t: str) -> list[float]:
        v = [0.0] * self.dim
        s = f"  {t.lower()}  "
        for i in range(len(s) - 2):
            h = int.from_bytes(hashlib.blake2b(s[i:i + 3].encode(), digest_size=4).digest(), "little")
            v[h % self.dim] += 1.0 if h & 1 << 31 else -1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


class QwenEmbedder:
    name, dim = "Qwen/Qwen3-Embedding-0.6B", DIM

    def __init__(self, device: str | None = None, batch_size: int = 16):
        from sentence_transformers import SentenceTransformer  # ağır bağımlılık: yalnızca burada
        self.model = SentenceTransformer(self.name, device=device)
        self.batch_size = batch_size

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(texts, batch_size=self.batch_size, normalize_embeddings=True).tolist()

    def embed_query(self, text: str) -> list[float]:
        return self.model.encode([text], prompt_name="query", normalize_embeddings=True)[0].tolist()


def get_embedder(name: str) -> Embedder:
    """Qwen runs on CPU by default (TEYIT_EMBED_DEVICE to override): GPU/MPS kernels are not guaranteed bit-identical
    across runs, and retrieval must be reproducible for cached answers to replay (Step 9)."""
    import os
    return QwenEmbedder(device=os.environ.get("TEYIT_EMBED_DEVICE", "cpu")) if name == "qwen" else HashEmbedder()
