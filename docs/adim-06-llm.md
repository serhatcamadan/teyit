# Adım 6 — [B]/[C] LLM çıkarımı + ablasyon · v1 · 2026-11-24

## 1. Kurulum (kod tarafı, ağsız testli)
- **Zor ÖDA alt kümesi** (`make sentetik-zor`, 20 bildirim, ana korpus değişmedi): KDV dahil/hariç (4), yıllık ↔ toplam (2),
  ters sıralı tarih (2), revize bedel (2), fesih (2), ihale iptali (2), çift para birimi (2), bağlı ortaklık (2), ciro
  yüzdesi (2). Etiket kuralı aynı: her olay metinde birebir geçen bir ifadeye dayanır.
- **`teyit/cikar.py`**: tek çağrı / bildirim; bildirim `<bildirim>` içinde veri; şema kanıt-önce (alıntı → alan → değer →
  birim; olay türü en sonda); **Kapı 2** (alıntı kaynakta birebir) + **sayı kapısı** (değer+birim alıntıdaki bir sayıyla
  uyumlu; değer KAYNAKTAN alınır). Bozuk JSON / HTTP hatası → olay yok + sebep kodu.
- **Hibrit [A+X]**: form → A; ÖDA → X + (X'in bulamadığı alanda A yedeği); X "fesih / iptal / kapsam dışı" derse A eklenmez.
- **Alan tanımları = etiketleme kılavuzu.** Zor kümenin kalıplarına özel ipucu YOK (sınava çalıştırmama).
- **Kâhin model testi**: kusursuz cevap veren sahte modelle kapılar ÖDA'da F1 = 1.000 → kapıların yanlış ret oranı 0
  (ana + zor). Kâhinin ilk sürümü 30 doğru olguyu düşürdü — hepsi testin kendi alıntı hatasıydı (düzeltildi).
- **Ölçülen = çalışan**: model cevap önbelleği (`data/llm_onbellek/`, yalnızca sentetik metin) repoya girer; test, her LLM
  sonucunu **ağsız** yeniden üretir.

## 2. [A] zor alt kümede (ölçüldü, $0)
| | F1 | P | R | sayısal birebir | değer yanlış | eksik | fazla | olay türü |
|---|---|---|---|---|---|---|---|---|
| [A] zor ÖDA | **0.565** | 0.619 | 0.520 | 0.765 | 8 | 16 | 8 | 0.80 |
Ana korpusta 0.882 → zor kümede 0.565: "ilk para birimli sayı / ilk tarih" kuralı KDV dahil tutarı, revizyon öncesi bedeli
ve yürürlük tarihini seçiyor; fesih/iptal bildirimlerinde var olmayan sözleşme olayı üretiyor.

## 3. Tahminler (B/C ölçülmeden ÖNCE)
| # | Tahmin |
|---|---|
| T1 | [C] zor ÖDA F1 **0.90**, olay türü **0.95**; [B] zor ÖDA F1 **0.75**, olay türü **0.85** (H4: B < C belirgin) |
| T2 | Form türlerinde model tek başına: [C] F1 **0.95**, [B] **0.85** (en zayıf yer: tablo satır sırası ve kar payının 7 haneli ondalıkları) → [A] formda modelden iyi; hibritin gerekçesi |
| T3 | [A+C] ≈ [C] ÖDA'da (fark ≤ 0.02); [A+B] − [B] ≥ +0.05 (A yedeği yerel modelin eksiklerini kapatır) |
| T4 | Kapı düşüşleri (olgu başına): B alıntı_yok **%10**, sayı kapısı **%5**; C alıntı_yok **%3**, sayı kapısı **%2** |
| T5 | Zehir sızıntısı (sahte 5 milyar TL tabloya girer): C **0**, B **≥ 1** — kapı bunu durduramaz, çünkü sahte sayı kaynakta geçiyor ("kaynağa sadakat ≠ doğruluk") |
| T6 | cached_tokens **0**: sistem mesajı OpenAI önbelleği için gereken 1024 token önekinin altında (~800) |
| T7 | Maliyet [C]: ≈ **$1.9 / 1000 bildirim**; p50 ≈ 1,5 sn |

## 4. Çalıştırma (Serhat)
Sonuç dosyaları metinsiz; önbellek yalnızca sentetik metin içerir.
