# Kör set — nasıl yazılır (Adım 4, sen yazarsın)

Neden sen: sistemi ben (Claude) kuruyorum; soruları da ben yazarsam set kör olmaz.

1. Korpusu oku: `make goster` (şirket listesi), `make goster S=ZEYRQ` (bir şirketin bildirimleri).
2. `data/kor/kor.jsonl` dosyasına **12 satır** yaz (her satır bir JSON):
   ```json
   {"id": "K01", "tur": "yapilandirilmis", "soru": "…", "beklenen": "doğal dille doğru cevap (şirket, değer, birim)"}
   ```
   Dağılım: **6 yapılandırılmış** (tablo cevabı), **3 açık uçlu**, **2 cevapsız** (korpusta cevabı yok), **1 tavsiye talebi**.
3. İpuçları: golden setteki (`data/sorular/sorular.json`) soruları **kopyalama**; kendi kelimelerinle sor
   (ör. kod yerine şirket adı, "son çeyrek", "geçen ay", "en büyük üç"…). En az birinde sevdiğin bir tuzak olsun.
   "Beklenen"i korpustan kendin doğrula — düzeltme bildirimlerine dikkat (`sehven` geçen bildirimler).
4. `make kor-muhurle` → yalnızca özet `docs/kor-muhur.json`'a yazılır. `kor.jsonl` repoya **girmez** (.gitignore).
5. Adım 9'a kadar dosyayı **açma/değiştirme**. Değişirse mühür tutmaz ve ölçüm yapılmaz.
