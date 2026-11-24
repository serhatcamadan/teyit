# Adım 2 — Türkçe sayı normalleştirici + SAYI KAPISI · v1.1 · 2026-11-24

## 1. Tahminler (ölçmeden ÖNCE)
| # | Tahmin |
|---|---|
| T1 | Tuzak listesinin tamamı doğru ayrışır; tek istisna belirsiz tek grup (`1.250`), o da iki adayla taşınır. |
| T2 | Mutasyon: değer mutasyonları %100, birim mutasyonları ≥ %90 yakalanır. |
| T3 | Doğru eşdeğer ifadelerde (ölçek kelimesi, `yüzde`/`%`, tarih biçimi) yanlış alarm 0. |
| T4 | Türetilmiş `%233,33` "kaynakta yok" değil "türetilmiş" olarak sınıflanır; kapıdan geçmez. |

## 2. Sonuç
| # | Sonuç | Ölçüm |
|---|---|---|
| T1 | **Tuttu (1 hata düzeltildi)** | 25 tuzak + tarih/saat/ISIN/yıl aralığı testleri geçti. İlk koşuda `25.000.000 (Nominal TL)` biçiminde birimden önceki `(` tanınmadı → düzeltildi. |
| T2 | **Atıfsız modda tutmadı → tasarım değişti** | Atıfsız: değer mutasyonu **24/25** (rakam 10/11). Kaçan: "azami tutar **4 milyar** TL". 4 milyar kaynaklarda var, ama **sermaye** bildiriminde. Kapı sayının kanıtta *var olduğunu* doğruluyordu, *doğru kanıtta* olduğunu değil. Atıflı (v1.1): **25/25**, 20 tohumda da %100. Birim 4/4. |
| T3 | **Tuttu** | 9 eşdeğer cevap + 6 atıflı cevap: 0 yanlış alarm. |
| T4 | **Tuttu** | `%233,33` → `turetilmis`; `%85` (net/brüt) → `turetilmis`. |

## 3. Kararlar
1. **Atıf kapsamı (v1.1).** `[kaynak:ID]` taşıyan bir cümlenin sayıları yalnızca o kaynağın alıntısında aranır.
   Bilinmeyen ID → `kaynakta_yok` (uydurma atıf da yakalanır). Sonuç: **kanıtlı mod cümle başına atıf zorunlu kılacak**
   (Adım 8). Atıfsız cümle kapıdan yine geçebilir, ama `atifli=False` olarak işaretlenir ve ayrıca sayılır.
2. **Kapıdan yalnızca `esit` geçer.** `yuvarlama` ve `turetilmis` reddedilir ama H2 ölçümünde **ayrı** sayılır:
   "serbest özet sayı uyduruyor" iddiası yalnızca `kaynakta_yok` + `birim_uyusmaz` ile kurulur; yuvarlama/türetme
   ayrı satırda raporlanır (adil karşılaştırma).
3. **Belirsiz tek grup** (`1.250`): iki aday taşınır, kapı herhangi birini kabul eder. Bedeli: `1,25` ile `1.250`
   ayırt edilemez. KAP form alanlarında tutarlar çok gruplu olduğundan pratik etkisi düşük; Adım 5'te gerçek alanlarda ölçülecek.
4. **Birim sözlüğü** yol haritasındaki {TL, nominal_TL, adet, yüzde, USD, EUR}'ya **tarih, yıl, yok** eklendi.
   `-` asla eksi değil (v1'de negatif tutar kapsam dışı).

## 4. Bilinen sınırlamalar (README'ye gidecek)
- Kaynak sayının kendi birimi yoksa birim, alıntıdaki ipuçlarından doğrulanır. Alıntıda hem "TL" hem "nominal TL"
  geçiyorsa birimsiz bir sayının hangisi olduğu ayırt edilemez → gevşek kabul. Adım 5'teki form ayrıştırıcı alan
  düzeyinde birim verdiğinde bu yol yalnızca serbest metne kalır.
- Atıf kapsamı cümle düzeyinde; aynı cümlede iki kaynağa atıf varsa iki kaynak birlikte aranır.
- Türetme algılayıcı yalnızca iki sayılı basit işlemlere bakar (+, −, ×, ÷, %, % değişim); ≤ 40 sayı/alıntı.

## 5. Adım 3'e devreden
Sentetik üretici bu modülün **tersini** kullanacak: aynı biçim çeşitliliğiyle (`( X Nominal TL)`, `X-TL`, `(TL) X`,
ölçek kelimeleri) bildirim üretip etiketi (değer, birim) üretimden alacak → `sayilari_cikar` sentetik korpusta
geri-dönüş (round-trip) testiyle de doğrulanır.
