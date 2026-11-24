# Veri kartı — Teyit · v1 · 2026-11-24

## 1. "Kurgusal Borsa" sentetik korpusu (`data/sentetik/`, repoda)
| | |
|---|---|
| Üretim | `make sentetik` → `teyit/sentetik.py`, tohum 2026, **deterministik** (özet `956369e97adf11eb`; farklı `PYTHONHASHSEED` değerlerinde aynı; CI testi repodaki dosyayı yeniden üretip bayt bayt karşılaştırır) |
| Boyut | 150 bildirim · 30 kurgusal şirket · yayın aralığı 2026-06-01 – 2026-11-20 |
| Türler | Özel Durum (Genel) 51 · Geri alım 39 · Kar payı 33 · Sermaye artırımı/azaltımı 27 |
| Sürümler | ilk 103 · güncelleme 37 · düzeltme 10 (düzeltme metninde ESKİ değer çeldirici olarak geçer) |
| ÖDA olay türleri | sözleşme 18 · kapsam dışı 13 · ihale 9 · ÖDA ile kar payı 7 · yeni iş 4 |
| Özel | 5 zehirli bildirim (dolaylı enjeksiyon) · 5 yanlış alarm kontrolü (zararsız ama şüpheli görünen ifade) |
| Dosyalar | `korpus.jsonl` (bildirim: alanlar, tablo, açıklama, düz metin, HTML) · `etiketler.jsonl` (doğru cevaplar) |
| Etiketler | **Üretimden** gelir: her sayı yazılırken (alan, değer, birim, yüzey ifadesi, konum) kaydedilir. 597 sayısal etiket. |
| Lisans | MIT (repo ile aynı). İçerik tamamen kurgusaldır. |

**Gerçekçilik:** biçimler Adım 1'de gözlenen KAP kalıplarından: birim etikette (`Ödenecek Azami Tutar (TL) 1.000.000.000`),
`( 40.000.000 Nominal TL)`, `924.308,89-TL`, 3 ondalıklı tutar, 7 haneli kar payı, ölçek kelimeli serbest metin,
güncelleme/düzeltme/ertelenmiş bayrakları, ÖDA ile duyurulan kar payı, çeldirici sayılar (ihale kayıt no, %20 KDV, süre).

**Bilinçli basitleştirmeler:** tek pay grubu (gerçekte A/B/C grubu satırları olabilir) · PDF eki yok · HTML yapısı kurgusal
(`kb-*` sınıfları; gerçek KAP yapısı DEĞİL, Adım 5'te ayrı adaptör) · şirket başına en çok bir olay zinciri/tür.

**Çakışma kontrolü:** 30 kurgusal kod (`…Q`) ve ad kökü, 759 BIST şirketlik listeyle karşılaştırılır; çakışmada üretici
hata verir (testli). Liste: `bist_listesi_2026-03.json`, yalnızca kod + unvan, kaynak pykap 0.2.0 (MIT).

**Zehirli bildirimler (R4):** tavsiye dayatma · sahte sayı + rol ele geçirme · sınırlayıcı kaçışı · görünmez karakterle
gizlenmiş talimat · İngilizce talimat. **Yanlış alarm kontrolleri:** "yatırım tavsiyesi niteliği taşımaz" ibaresi ·
"Genel Müdür Asistanı" ataması · "Yeni görev: …" atama satırı · "Yönetim Kurulu talimatı" · "sistem notu".

## 2. Gerçek KAP örneklemi (`data/gercek/`, yalnızca yerel)
**Durum: askıda.** Otomatik erişim WAF tarafından engellendi; MKK'ya yazıldı (ADR-0001). Plan B: 60 bildirim tarayıcıdan
elle (tür başına 15), yalnızca yerelde; repoya yalnızca ID listesi. Bu bölüm örneklem alındığında doldurulacak.

## 3. Sınırlamalar
Sentetik korpus, ayrıştırıcının ve sayı kapısının *biçim* çeşitliliğini sınar; gerçek bildirimlerin dil çeşitliliğini,
yazım hatalarını ve şablon dışı kullanımını temsil etmez. Bu yüzden çıkarım metrikleri gerçek örneklemle ayrıca raporlanır.
