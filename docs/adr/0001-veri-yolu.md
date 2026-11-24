# ADR-0001 — KAP veri yolu: kendi ince istemcimiz, dürüst kimlik, nazik indirme

- Durum: **Askıda — MKK yanıtı bekleniyor** · 2026-11-23 önerildi, 2026-11-24 güncellendi

## Bağlam
Ham erişim için iki kütüphane var: `pykap` 0.2.0 (Mart 2026) ve `kap-client` 1.2.0 (Temmuz 2026, MIT). İkisi de bildirim
listesini ve ekleri veriyor, **bildirim gövdesini** (form alanları, serbest metin) vermiyor. Teyit'in bütün değeri
gövdede. `kap-client`, KAP'ın WAF'ını geçmek için tarayıcıyı taklit eden bir User-Agent kullanıyor.

## Karar
1. `teyit/kap_istemci.py`: httpx ile iki çağrı. Liste: `POST /tr/api/disclosure/members/byCriteria` (gövde biçimi
   kap-client'tan). Detay: `GET /tr/Bildirim/{id}` HTML. Kütüphaneler bağımlılık değil, referans.
2. **Dürüst kimlik:** `User-Agent: TeyitArastirma/0.1 (kişisel portfolyo; ≥2 sn; repo bağlantısı)`. WAF reddederse
   sessizce tarayıcı taklidine geçilmez; istemci `ErisimEngeli` atar, karar insana kalır.
3. **Nezaket kodla zorlanır (testli):** istekler arası ≥ 2 sn + sapma; disk önbelleği (aynı istek bir daha ağa
   çıkmaz); koşu başına istek bütçesi; robots.txt RFC 9309'a göre (4xx → kısıt yok, 5xx/hata → fail-closed);
   401/403/429'da tekrar deneme yok; yalnızca KAP alan adına istek.
4. Örneklem ~250–300 bildirim, tek seferlik, önbellekten tekrar kullanılır. Toplam ağ isteği < 400.

## Alternatifler
- `kap-client`'ı doğrudan kullanmak: gövde yok, UA taklidi var → reddedildi.
- Üçüncü taraf aynalar (haber siteleri, Borsacoo): biçim bozulmuş, lisans daha belirsiz → reddedildi.
- Veri yayın kuruluşu lisansı: portfolyo projesi için orantısız; ürünleşirse doğru yol bu (sınırlamalar bölümüne).

## Açık soru (spike sonrası)
WAF dürüst UA'yı reddederse: (a) MKK'ya izin e-postası + (b) 60 golden bildirimi tarayıcıdan elle kaydetmek önerilir.

## Güncelleme 2026-11-24 — açık soru gerçekleşti
Dürüst UA ile `www.kap.org.tr/robots.txt` → HTTP 666 (WAF). Tarayıcıdan da MKK engel sayfası (hata no `3225863-PPE14`).
- (c) tarayıcı taklidi **reddedildi**: açık bir engeli kimlik gizleyerek aşmak, projenin "güvenilir AI" iddiasıyla çelişir.
- (a) uygulandı: kapdestek@mkk.com.tr adresine hata bildirimi + kapsam açıklaması + izin/kanal sorusu gönderildi.
- Yanıta kadar `data/gercek/KAP_DURDURULDU` → istemci ağa çıkmaz (kodla zorlanır, testli).

Yanıta göre:
| MKK yanıtı | Yol |
|---|---|
| İzin (koşullu da olsa) | Koşullar ADR'ye yazılır, dosya kaldırılır, spike S1'den tekrar. |
| Ret ya da yanıt yok (≤ 5 iş günü) | (b): 60 golden bildirim tarayıcıdan **elle**, insan hızında kaydedilir; ölçümler 60 gerçek + sentetik korpusla yapılır. 250–300 hedefi düşer, README'de sınırlama olarak yazılır. |
| Önerilen kanal (veri hizmeti/API) | Maliyet ve koşul değerlendirilir; portfolyo için orantısızsa (b). |
