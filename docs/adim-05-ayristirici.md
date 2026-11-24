# Adım 5 — [A] deterministik ayrıştırıcı + çıkarım ölçüm düzeneği · v1.1 · 2026-11-24

## 1. Tahminler (ölçmeden ÖNCE) ve sonuç
| # | Tahmin | Sonuç |
|---|---|---|
| T1 | Form türleri sentetik alan F1 ≥ 0.99 (çembersel; kanıt değil) | **İlk ölçümde tutmadı: 0.863.** Düzeltmeden sonra 1.000. |
| T2 | ÖDA: sayısal alanlar ≥ 0.85, karşı taraf 0, ÖDA toplam ≈ 0.70 → karar-kurali.md'deki "[A] ÖDA ≤ 0.40" tutmaz | **Yarı tuttu.** Sayısal alanlar **1.000** (tutar, tarih, süre, ÖDA kar payı), karşı taraf **0/31**, ÖDA F1 **0.882** (tahminden yüksek). H1'in ÖDA kısmı sentetikte tutmadı (0.882 > 0.40), beklendiği gibi. |
| T3 | Sentetik form alanlarında birim karışıklığı 0 | **İlk ölçümde tutmadı: 66** (hepsi kar payı brüt/net). Düzeltmeden sonra 0. |
| T4 | Kurgusal HTML okuyucu 150/150 | **Tuttu.** |

## 2. İlk ölçüm (v1) — saklanan sonuç
| grup | F1 | doğru/altın | birim uyuşmaz | eksik |
|---|---|---|---|---|
| form | 0.863 | 415/481 | **66** | 0 |
| ÖDA | 0.882 | 116/147 | 0 | 31 |

**Kök neden:** etiket "**1 TL Nominal Değerli Paya** Ödenecek Nakit Kar Payı - Brüt **(TL)**". v1, etikette "nominal"
kelimesini görünce birimi nominal_TL saydı. Oradaki "nominal" ölçülen miktarı değil hesap bazını niteliyor ("nominal
değeri 1 TL olan pay başına ödenen nakit TL"). Tablo başlığındaki "**Nominal Tutarı** (TL)" ise gerçekten nominal miktar.
→ v1.1: baz ifadesi ("N TL nominal değerli pay") birim çıkarımından önce atılır; "nominal" yalnızca "nominal tutar" /
"nominal TL" biçiminde birimdir. Regresyon testi eklendi.

**Ders (H3 için ilk kanıt):** üreticiyi de ayrıştırıcıyı da aynı kişi yazdığı halde birim karışıklığı çıktı ve tüm
hataların %100'ü bu sınıftaydı. H3'ün "en sık hata sınıfı birim karışıklığı" iddiası gerçek veride de sınanacak.

## 3. Taban çizgi (v1.1) — README'deki "model yok" satırı
| grup | F1 | P | R | sayısal birebir | doğru/altın | birim uyuşmaz | eksik |
|---|---|---|---|---|---|---|---|
| form (alan + tablo) | 1.000 | 1.000 | 1.000 | 1.000 | 481/481 | 0 | 0 |
| ÖDA serbest metin | 0.882 | 1.000 | 0.789 | 1.000 | 116/147 | 0 | 31 (yalnızca karşı taraf) |
| toplam | 0.975 | 1.000 | 0.951 | 1.000 | 597/628 | 0 | 31 |

Bayrak doğruluğu 1.000 · ÖDA olay türü doğruluğu 1.000 (51 bildirim).

## 4. Bu rakamlar neyi kanıtlamaz
1. **Form F1 = 1.000 çemberseldir.** Etiket sözlüğü, üreticinin etiketleriyle aynı. Sözlükte olmayan eş anlamlı bir
   etiket hiç okunmaz (testle belgelendi). Gerçek 60 bildirim (Adım 4b) belirleyici.
2. **Sentetik ÖDA fazla düzenli.** "Para birimli ilk sayı = tutar" gibi genel kurallar bile şablonlarda kusursuz çalışıyor.
   Gerçek ÖDA'da birden çok tutar (KDV dahil/hariç, toplam/yıllık), tarih (imza/başlangıç/bitiş) ve ilişki türü olur.
3. Bu yüzden Adım 6'daki ablasyonda LLM'in sentetik ÖDA'ya katkısı büyük ölçüde **karşı taraf adıyla** sınırlı görünecek;
   asıl ablasyon gerçek ÖDA'da.

## 5. Adım 6'ya devreden
- LLM çıkarımı ÖDA'da: karşı taraf + sayısal alanlar; kanıt-önce şema (alıntı → alan → değer), Kapı 2 + sayı kapısı.
- Önerim: sentetik ÖDA'ya **zorlaştırılmış** 20 bildirimlik bir alt küme (çok tutarlı, çok tarihli, olumsuz ifade:
  "sözleşme feshedilmiştir", "teklif verilmiş ancak ihale iptal edilmiştir"). Böylece [A]'nın gerçek sınırı görünür ve
  gpt alt kümesi (~$0.25) anlamlı bir yere harcanır.
