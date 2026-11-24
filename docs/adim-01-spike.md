# Adım 1 — Repo iskeleti + KAP erişim spike'ı · v1 · 2026-11-23

## 1. Tahminler (ölçmeden ÖNCE yazıldı)

| # | Tahmin |
|---|---|
| T1 | robots.txt genel taramaya izin verir, bazı yolları yasaklar. Kullanım koşulları çoğaltmayı/ticari kullanımı kısıtlar → "gerçek veri yalnızca yerelde" kararı doğrulanır. |
| T2 | Yeni kap.org.tr JS ile render edilir (Next.js). Ham HTML'de bildirim içeriği eksik, arkada JSON API var. |
| T3 | Geri alım / kar payı / sermaye artırımı HTML form (etiket→değer + tablo), PDF değil. ÖDA serbest metin HTML; ekler PDF. |
| T4 | `pykap` eski site yapısına bağlı, büyük olasılıkla bozuk; `kap-client` belirsiz → kendi istemci. |
| T5 | pg_textsearch: Timescale BM25 eklentisi, `USING bm25` + `<@>`; henüz 1.0 öncesi, API kayabilir. |

## 2. Web doğrulaması (2026-11-23) — tahminlerle karşılaştırma

| # | Sonuç | Bulgu |
|---|---|---|
| T1 | **Açık** | robots.txt bu ortamdan okunamadı (iki farklı araç da hata verdi) → yerel spike S1'de ölçülecek. kap.org.tr alt bilgisinde kullanım koşulları/yasal uyarı bağlantısı YOK (genel-bilgi sayfası incelendi). SPK'nın MKK sayfasına göre bildirimler, **sözleşmeli veri yayın kuruluşları** üzerinden eş anlı dağıtılıyor → yeniden dağıtım lisanslı bir faaliyet. Karar değişmez: gerçek metin repoya/canlıya girmez. |
| T2 | **Muhtemelen tutmadı** | `/tr/about/genel-bilgi` sunucuda render ediliyor. `/tr/Bildirim/{id}` çekiminde form alanları ve tablolar görünür durumda; SSR mı, JS mi kesin değil → S4 ölçecek. Ek uç: `/tr/api/BildirimPdf/{id}` (bildirimin kendi PDF dökümü, ek değil). |
| T3 | **Tuttu (+ önemli ek)** | Geri alım formu: üst bilgi + 3 bayrak + ~9 alan + işlem tablosu (İşlem Tarihi, Nominal Tutar, Sermayeye Oranı, İşlem Fiyatı…). Kar payı: Brüt/Net TL ve %, stopaj, hak kullanım/ödeme/kayıt tarihleri, pay grubu + ISIN. Sermaye: kayıtlı tavan, mevcut, ulaşılacak, iç kaynak kırılımı. **Ek:** üçüncü taraf bir aynada ÖDA alanları taksonomi adlarıyla görünüyor (ör. `oda_DelayedAnnouncementFlag`, `oda_ExplanationTextBlock`) → formlar XBRL benzeri bir taksonomiye dayanıyor olabilir; ayrıştırıcı Türkçe etiket yerine eleman adına bağlanabilir. S4 doğrulayacak. |
| T4 | **Tutmadı (yarı)** | İkisi de yaşıyor: `pykap` 0.2.0 (12.03.2026, MIT), `kap-client` 1.2.0 (17.07.2026, MIT, httpx+pydantic). Ama ikisi de bildirim **gövdesini** vermiyor (liste + ek indirme). `kap-client` WAF için tarayıcı taklidi User-Agent kullanıyor. → Kendi ince istemcimiz (ADR-0001); liste gövde biçimi kap-client'tan alındı. |
| T5 | **Tutmadı** | v1.0 GA 03.04.2026; README'deki son sürüm v1.4.0. PG **17 ve 18**. `text_config` zorunlu; `<@>` negatif skor döner (küçük = iyi); hazır ifade/PL-pgSQL/parçalı indekste `to_bm25query(q, 'indeks_adi')` **zorunlu** → psycopg ile hep bu biçim. Türkçe yapılandırma README'de yok; PG'nin yerleşik `turkish` snowball yapılandırması `pg_ts_config`'ten kontrol edilecek (Adım 7). Docker imajı yok, hazır ikili var → kendi imajımız: `pgvector/pgvector:pg18` + pg_textsearch ikilisi. |

## 3. Yol haritasını etkileyen yeni bulgular

1. **Üç bayrak, bir değil.** Formlarda "Güncelleme mi?", "Düzeltme mi?", "Ertelenmiş mi?" bayrakları var. Yol haritası yalnızca *düzeltme*yi düşünüyordu. Gözlenen örneklerde **güncelleme çok yaygın** (geri alım programının ilerleyişi, kar payı tarih belirleme, sermaye artırımında SPK başvurusu → onay → tescil). Anlamları farklı: *düzeltme* = önceki yanlıştı (geçersiz kılar), *güncelleme* = aynı olayın yeni durumu (zincire eklenir, eskisi tarihçede kalır). → events şemasında `surum_turu ∈ {ilk, guncelleme, duzeltme}` (Adım 7).
2. **Tür ≠ olay.** BIST, geri alımını şablon yerine ÖDA ile açıklayan şirketler olduğunu duyurmuş; bir şirket de kar payı dağıtımını ÖDA (Genel) ile açıklamış. "Son 3 ayda geri alım açıklayanlar" sorusu yalnızca şablon türünden cevaplanırsa eksik kalır. → Kapsam ADR'sine açık soru olarak eklendi (Adım 4'te karar).
3. **Türetilmiş sayı, H2'nin en olası biçimi.** Mevcut bir AI özetleme sitesinin bir sermaye artırımı özeti, kaynakta geçmeyen bir **artış yüzdesi** içeriyordu (mevcut ve ulaşılacak sermayeden hesaplanmış). Uydurma değil ama kaynakta birebir yok. → Sayı kapısı "türetilmiş" sayıyı nasıl ele alacak? Adım 2'de karar: reddet / `turetilmis` etiketiyle formülünü göster.
4. **Sayı biçimi tuzakları (Adım 2 test listesine):** `4.930.000.000,000` (3 ondalık), `238,16425`, `( 40.000.000 Nominal TL)` (parantez + boşluk), `924.308,89-TL` (eksi değil, ayraç), fon serbest metninde **noktalı ondalık** `0.1474188170477262 TL`, `%233,33`, tablo hücresinde birimsiz `0,0006` (birim sütun başlığında: "Sermayeye Oranı (%)").
5. **Pay grubu satırları.** Kar payı ve sermaye tabloları pay grubu başına satır (A/B/C Grubu, İşlem Görüyor/Görmüyor, ISIN). Bir "olay" tek değer değil, grup başına değerler kümesi.

## 4. Yerel spike — karar kuralları (ölçmeden ÖNCE)

`make spike` → `docs/spike-01-olcum.json`. Çıktıya göre:

| Ölçüm | Sonuç | Karar |
|---|---|---|
| S1 robots | `/tr/Bildirim/` veya liste API'si yasak | Otomatik indirme YOK. Gerçek örneklem elle (tarayıcıdan 60 golden bildirim), geri kalanı sentetik. ADR-0001 güncellenir. |
| S1 robots | hata (5xx/bağlantı) | Fail-closed; ertesi gün tekrar. Tekrar ederse yukarıdaki gibi. |
| S2 WAF | dürüst UA ile 403/429 | DUR. Seçenekler (senin kararın): (a) MKK/KAP'a izin e-postası, (b) elle 60 bildirim, (c) tarayıcı UA taklidi. Önerim (a)+(b); (c) önerilmez. |
| S4 SSR | `ssr_orani ≥ 0.9` | Ayrıştırıcı ham HTML üzerinde. |
| S4 SSR | `< 0.9` ve `next_data_json`/`next_rsc_akisi` var | Gömülü JSON'dan ayrıştır. |
| S4 SSR | ikisi de yok | `/tr/api/BildirimPdf/{id}` dökümü değerlendirilir (yol haritası riski gerçekleşti). |
| S4 taksonomi | ≥ 15/20 sayfada önek var | Ayrıştırıcı taksonomi eleman adına bağlanır (etiket metni yalnızca yedek). |
| S3 tür sayıları | 14 günde herhangi bir tür < 5 | `--gun 30` ile tekrar (önbellek sayesinde yalnızca yeni istekler ağa çıkar). |

## 5. Yerel sonuç (2026-11-24)

| Ölçüm | Değer | Tahmin tuttu mu? |
|---|---|---|
| `www.kap.org.tr/robots.txt` (dürüst UA, curl + httpx) | **HTTP 666** — standart dışı kod, WAF engeli | T1 — ölçülemedi |
| `kap.org.tr/robots.txt` | 307 → `/en/robots.txt` (dil yönlendirmesi; asıl site www) | — |
| Aynı adres, gerçek tarayıcıdan | MKK erişim engeli sayfası, hata no `3225863-PPE14`, iletişim kapdestek@mkk.com.tr | — |
| WAF (dürüst UA) | **reddetti** → §4 kuralı: DUR | — |
| liste / SSR / taksonomi / ekler | ölçülmedi (S1'de durdu) | T2, T3 açık |

**Değerlendirme.** Fail-closed davranış tasarlandığı gibi çalıştı: v1.1, bilinmeyen 666 kodunu hata saydı ve tek
robots isteğinden sonra durdu. Toplam ağ isteği: spike ×2 + kap-tani ×2 ≈ 5. Engel tarayıcıya da uygulandığı için
IP düzeyinde olabilir. Ana sayfa testiyle ayırt edilecek.

**Karar (§4 tablosuna göre).** Tarayıcı taklidi yok. MKK'ya hata numarasıyla birlikte bildirim + izin talebi gönderildi.
Yanıta kadar `data/gercek/KAP_DURDURULDU` dosyası duruyor: kap_istemci v1.2 ve `make kap-tani` bu dosya varken ağa
çıkmaz. Gerçek veri gerektirmeyen adımlar (2 sayı kapısı, 3 sentetik üretici) beklemeden ilerler.

**Ders (README "sınırlamalar"a).** Kalkan'daki "savunmanın yanlış alarmı" dersi burada ters yönden geldi: bu sefer
*bizim* istemcimiz başkasının savunmasına takıldı. Spike'ın yarım günlük ilk iş olması, veri yolunun 4. günde
değil 1. günde kırılmasını sağladı.
