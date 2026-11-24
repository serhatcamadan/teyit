"""TEYİT · test_kor.py — kör set mühürü                                  v1 · 2026-11-24"""
from __future__ import annotations

import json

import pytest

from tools import kor_muhurle as km


def _yaz(yol, dagilim):
    satir = [{"id": f"K{i:02}", "tur": t, "soru": "x", "beklenen": "y"} for i, t in enumerate(
        [t for t, n in dagilim.items() for _ in range(n)])]
    yol.write_text("\n".join(json.dumps(s) for s in satir) + "\n")


@pytest.fixture
def yerel(tmp_path, monkeypatch):
    monkeypatch.setattr(km, "KOR", tmp_path / "kor.jsonl")
    monkeypatch.setattr(km, "MUHUR", tmp_path / "muhur.json")
    return tmp_path


def test_muhurle_dogrula_ve_degisiklik_yakalanir(yerel, monkeypatch):
    _yaz(km.KOR, km.BEKLENEN)
    monkeypatch.setattr("sys.argv", ["x", "muhurle"])
    km.main()
    m = json.loads(km.MUHUR.read_text())
    assert m["adet"] == 12 and "soru" not in json.dumps(m)           # soru metni mühüre yazılmaz
    monkeypatch.setattr("sys.argv", ["x", "dogrula"])
    km.main()
    km.KOR.write_text(km.KOR.read_text().replace('"y"', '"z"', 1))
    with pytest.raises(SystemExit, match="UYUŞMUYOR"):
        km.main()


def test_ikinci_muhur_reddedilir_ve_dagilim_denetlenir(yerel, monkeypatch):
    _yaz(km.KOR, km.BEKLENEN)
    monkeypatch.setattr("sys.argv", ["x", "muhurle"])
    km.main()
    with pytest.raises(SystemExit, match="zaten"):
        km.main()
    _yaz(km.KOR, {"yapilandirilmis": 12})
    with pytest.raises(SystemExit, match="dağılım"):
        km.oku()
