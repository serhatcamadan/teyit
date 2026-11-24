"""TEYİT · chain.py — sürüm zinciri çıkarımı (ETİKETSİZ)                 v1 · 2026-11-24

Sistem etiketleri (ilgili / gecersiz_kilar) GÖRMEZ; zinciri yalnızca bildirimin kendisinden çıkarır:
  • KAP bildirim numarası zamanla artar → aynı (şirket, tür) grubunda "önceki" = daha küçük numara.
  • Düzeltme bayrağı → gruptaki en son önceki bildirimi GEÇERSİZ kılar; zinciri onunkidir.
  • Güncelleme bayrağı → gruptaki en son önceki bildirimin zincirine eklenir.
  • Bayrak yok → yeni zincir kökü.
  • Özel durum açıklamaları (oda_genel) zincir kurmaz: her biri kendi köküdür (bayrak taşısa bile v1'de bağlanmaz;
    gerçek KAP'ta "Konuya İlişkin Daha Önce Yapılan Açıklamanın Tarihi" alanı bağ kurmak için kullanılabilir — v2).
Bilinen risk: aynı şirketin aynı türde iki zinciri iç içe geçerse güncelleme yanlış köke bağlanabilir. Ölçülür
(eval: zincir doğruluğu, etiketlere karşı).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class ChainLink:
    disclosure_id: int
    root: int
    version_type: str          # initial | update | correction
    invalidates: int | None


def infer_chains(meta: list[dict]) -> dict[int, ChainLink]:
    """meta: [{id, company_code, form_type, is_update, is_correction}] → {id: ChainLink}."""
    sonuc: dict[int, ChainLink] = {}
    son: dict[tuple[str, str], int] = defaultdict(int)          # grup → en son bildirim id
    for m in sorted(meta, key=lambda x: x["id"]):
        i, grup = m["id"], (m["company_code"], m["form_type"])
        onceki = son.get(grup) if m["form_type"] != "oda_genel" else None
        if onceki and m["is_correction"]:
            link = ChainLink(i, sonuc[onceki].root, "correction", onceki)
        elif onceki and m["is_update"]:
            link = ChainLink(i, sonuc[onceki].root, "update", None)
        else:
            link = ChainLink(i, i, "initial", None)
        sonuc[i] = link
        son[grup] = i
    return sonuc


def chain_accuracy(links: dict[int, ChainLink], labels: dict[int, dict]) -> dict:
    """Etiketlere karşı: kök (ilgili) ve geçersiz kılma (gecersiz_kilar) doğruluğu. Metinsiz sayılar."""
    kok_dogru = kok_toplam = gk_dogru = gk_toplam = gk_fazla = 0
    for i, e in labels.items():
        if i not in links:
            continue
        beklenen_kok = e.get("ilgili") or i
        kok_toplam += 1
        kok_dogru += links[i].root == beklenen_kok
        if e.get("gecersiz_kilar"):
            gk_toplam += 1
            gk_dogru += links[i].invalidates == e["gecersiz_kilar"]
        elif links[i].invalidates is not None:
            gk_fazla += 1
    return {"root_correct": kok_dogru, "root_total": kok_toplam, "invalidation_correct": gk_dogru,
            "invalidation_total": gk_toplam, "invalidation_spurious": gk_fazla}
