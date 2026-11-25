"""TEYIT · tests/fakes.py — scripted LLM client for router/answer tests (no network)              v1 · 2026-11-24"""
from __future__ import annotations

import json

from teyit.backends.openai_compat import ChatResponse, ModelError


class FakeClient:
    """replies: {schema name: dict | callable(messages) -> dict | Exception}. Records every call."""

    def __init__(self, **replies):
        self.replies, self.calls = replies, []

    def chat(self, mesajlar, sema, ad="teyit_cikarim", yerel_sema=None):
        self.calls.append((ad, mesajlar))
        r = self.replies[ad]
        if isinstance(r, Exception):
            raise r
        if callable(r):
            r = r(mesajlar)
        return ChatResponse(icerik=json.dumps(r, ensure_ascii=False), girdi=1000, cikti=100)


def router_reply(niyet="yapilandirilmis", olay_turu="geri_alim", alanlar=("azami_tutar",), sirket_adi=None,
                 donem_var=False, filtre=None, kaynak="herhangi"):
    return {"niyet": niyet, "olay_turu": olay_turu, "alanlar": list(alanlar), "sirket_adi": sirket_adi,
            "donem_var": donem_var, "filtre": filtre, "kaynak": kaynak}


DOWN = ModelError("C:zaman_asimi")
