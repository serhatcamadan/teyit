# Teyit — KAP Kanıt Analisti

> KAP bildirimlerinden doğrulanabilir bir **olay tablosu** çıkarır ve soruları **kanıtla** cevaplar:
> cevaptaki her sayının kaynak bildirimde birebir geçtiği kodla doğrulanır.

**Durum:** Adım 6/12 — LLM çıkarımı (kanıt-önce şema + Kapı 2 + sayı kapısı), zor ÖDA alt kümesi, ablasyon. Kör set mühürlü, [karar kuralı](docs/karar-kurali.md) ölçümden önce yazıldı. KAP otomatik erişimi MKK yanıtına kadar askıda
([ADR-0001](docs/adr/0001-veri-yolu.md)).

**İlk ölçüm (sayı kapısı mutasyon testi, sentetik):** atıfsız modda değer mutasyonlarının 24/25'i, cümle düzeyinde
atıfla 25/25'i yakalandı. Kaçan tek mutasyon, başka bir bildirimde geçen gerçek bir sayıydı → kanıtlı mod atıf zorunlu.

Portfolyo serisi "Güvenilir Türkçe AI": [Kalkan](https://github.com/serhatcamadan/kalkan) (model katmanı) →
**Teyit** (bilgi katmanı) → G (eylem katmanı, MCP).

## Ana iddia
KAP özetleme ve ham erişim zaten var. Teyit'in katkısı iki ölçüm:
1. Serbest LLM özeti **ne sıklıkla sayı uyduruyor** (ya da kaynakta olmayan sayı türetiyor)?
2. Kanıtlı mod bu oranı 0'a indirirken kaç soruyu "bilmiyorum"a çeviriyor?

## Model yok ↔ model var (ilk günden; Adım 5–6'da dolacak)

| Yapılandırma | Alan F1 | Sayısal birebir | Birim karışıklığı | Not |
|---|---|---|---|---|
| [A] deterministik ayrıştırıcı (model yok) | form 1.000 · ÖDA 0.882 | 1.000 | 0 | sentetik; form F1 çembersel (bkz. [Adım 5](docs/adim-05-ayristirici.md)); ilk ölçüm 0.863 / 66 birim hatası |
| [B] qwen3.5:4b yerel | — | — | — | |
| [C] gpt-5.4-mini | — | — | — | |
| [A+B] hibrit | — | — | — | |
| [A+C] hibrit | — | — | — | |

| Cevap modu | Uydurma sayı oranı | Doğru abstain | Not |
|---|---|---|---|
| Serbest özet | — | — | |
| Kanıtlı | — | — | |

## Kurulum
```bash
make kur && source .venv/bin/activate
make test
make sentetik   # korpusu yeniden üretir (deterministik; CI repodakiyle bayt bayt karşılaştırır)
make spike      # KAP erişim spike'ı: ≈25 istek, ≥2 sn aralık, sonuç docs/spike-01-olcum.json (metinsiz)
```

## Veri ilkesi
Gerçek KAP metni bu repoya **girmez** (yalnızca bildirim ID listeleri ve toplu metrikler). Demo ve testler sentetik
"Kurgusal Borsa" korpusuyla çalışır. Gerekçe: [ADR-0002](docs/adr/0002-kapsam-kvkk.md).

## Belgeler
[Adım 1 notu](docs/adim-01-spike.md) · [Adım 2 notu](docs/adim-02-sayi.md) · [Adım 3 notu](docs/adim-03-veri.md) · [Adım 4 notu](docs/adim-04-golden.md) · [Adım 5 notu](docs/adim-05-ayristirici.md) · [Adım 6 notu](docs/adim-06-llm.md) · [Karar kuralı](docs/karar-kurali.md) · [Veri kartı](data/veri-karti.md) · [ADR-0001 veri yolu](docs/adr/0001-veri-yolu.md) ·
[ADR-0002 kapsam/KVKK](docs/adr/0002-kapsam-kvkk.md)

Teyit yatırım tavsiyesi vermez ve kaynağa sadakati doğrular, bildirimin doğruluğunu değil.
