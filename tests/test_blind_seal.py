"""TEYİT · test_blind_seal.py — kör set mühürü                                  v1 · 2026-11-24"""
from __future__ import annotations

import json

import pytest

from tools import blind_seal as km


def _write_blind(yol, dagilim):
    satir = [{"id": f"K{i:02}", "tur": t, "soru": "x", "beklenen": "y"} for i, t in enumerate(
        [t for t, n in dagilim.items() for _ in range(n)])]
    yol.write_text("\n".join(json.dumps(s) for s in satir) + "\n")


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(km, "KOR", tmp_path / "kor.jsonl")
    monkeypatch.setattr(km, "MUHUR", tmp_path / "muhur.json")
    return tmp_path


def test_seal_verify_and_change_detected(isolated, monkeypatch):
    _write_blind(km.KOR, km.BEKLENEN)
    monkeypatch.setattr("sys.argv", ["x", "seal"])
    km.main()
    m = json.loads(km.MUHUR.read_text())
    assert m["adet"] == 12 and "soru" not in json.dumps(m)           # soru metni mühüre yazılmaz
    monkeypatch.setattr("sys.argv", ["x", "verify"])
    km.main()
    km.KOR.write_text(km.KOR.read_text().replace('"y"', '"z"', 1))
    with pytest.raises(SystemExit, match="UYUŞMUYOR"):
        km.main()


def test_second_seal_rejected_and_distribution_checked(isolated, monkeypatch):
    _write_blind(km.KOR, km.BEKLENEN)
    monkeypatch.setattr("sys.argv", ["x", "seal"])
    km.main()
    with pytest.raises(SystemExit, match="zaten"):
        km.main()
    _write_blind(km.KOR, {"yapilandirilmis": 12})
    with pytest.raises(SystemExit, match="dağılım"):
        km.read_blind()
