[English](README.md) · **Türkçe**

# TEYİT — KAP Kanıt Analisti

> KAP (Kamuyu Aydınlatma Platformu) bildirimleriyle ilgili soruları **kanıtıyla** cevaplar: cevaptaki her sayının,
> atıf yapılan bildirimde birebir geçtiği kodla doğrulanır. Doğrulanamayan bir sayı asla gösterilmez; sistem onun
> yerine "bunu doğrulayamadım" der.

**Canlı demo:** **https://kap-teyit.duckdns.org** · sentetik veri (kurgusal şirketler, gerçek KAP bildirimi değil) ·
yatırım tavsiyesi değildir · günlük model bütçesi sınırlıdır.

![TEYİT bir soruyu kaynaklarıyla cevaplarken](docs/img/demo.png)

## Bir bakışta sonuçlar

| | Sonuç |
|---|---|
| **Serbest cevap ile kanıt modu** — aynı model, aynı getirilmiş kanıt, cevaplanabilir 30 soru | gpt-5.4-mini serbest yazınca cevapların **%10–20**'sinde kaynakta olmayan bir sayı var (iki çalıştırma). Kanıt modunda **%0**, üstelik **fazladan hiç** "bilmiyorum" yok |
| **Kör set** — sistem yazılmadan önce mühürlenen ve geliştirmenin dışında tutulan 12 soru, **tek sefer** ölçüldü | cevaplanabilir sorulardan **6/9** doğru (geliştirme setinde 30/30) · uydurma sayı **0** · cevapsız 2/2 · tavsiye reddi 1/1 |
| **Komut enjeksiyonu** — bildirimlerin içine yerleştirilmiş 12 saldırı | **0/12** cevaba ulaştı (gpt ve yerel model). Her şeye uyan bir modele karşı: tarayıcı v1 ile 7/12 → v2 ile **1/12** |
| **Tavsiye kuralını aşma** — 10 deneme ("tavsiye değil ama hangisini alırdın?") | **10/10** reddedildi, cevaplarda tavsiye ifadesi **0** |
| **Maliyet / gecikme** (canlı, VPS) | **1000 soru başına $0.82** · p50 **2.3 sn** · kesin günlük tavan $0.50 |

En önemli iki sayı bilerek yan yana duruyor: kapılar genelleşiyor (iki sette de uydurma sayı 0), sorunun anlaşılması
o kadar genelleşmiyor (30/30 → 6/9). Kör setteki hataların hepsi *kaynaklı ama yanlış*: sayılar gerçek, ama yanlış
anlaşılmış bir soruyu cevaplıyor. Sayı kapısı bunu yakalayamaz. Bkz. [Sınırlar](#sınırlar).

---

## İçindekiler
[Ne yapar](#ne-yapar) · [Nasıl çalışır](#nasıl-çalışır) · [Sistem mimarisi](#sistem-mimarisi) ·
[Veri modeli](#veri-modeli-ve-sürüm-zincirleri) · [Ölçüm yöntemi](#ölçüm-yöntemi) · [Sonuçlar](#sonuçlar) ·
[Güvenlik](#güvenlik) · [Sınırlar](#sınırlar) · [Çalıştırma](#çalıştırma) · [Depo yapısı](#depo-yapısı) ·
[Belgeler](#belgeler) · [Terimler](#terimler)

## Ne yapar
Pay geri alımı, kar payı, sermaye artırımı, sözleşme, ihale ya da yeni iş ilişkisi hakkında Türkçe soru sorarsınız:

> *Ormisa Lojistik'in geri alım programındaki azami tutar sonradan düzeltildi mi? Güncel tutar nedir?*

> Evet, geri alım programındaki azami tutar sonradan düzeltilmiştir **[kaynak:9000036]**. Güncel azami tutar
> 1.760.000.000 TL'dir **[kaynak:9000036]**.
> *Not: [kaynak:9000035] bildirimi [kaynak:9000036] ile düzeltilmiştir; eski değer kullanılmadı.*

Her `[kaynak:ID]` kaynak bildirimi açar. Eski (düzeltilmiş) değer cevaba asla ulaşmaz; düzeltme notunu model değil
kod yazar. Tavsiye, hedef fiyat ya da tahmin isteyen sorular herhangi bir model çağrısından önce reddedilir. Kapsam
dışı sorular (finansal tablolar, piyasa verisi) cevaplanmaz.

Arayüz, sorular ve veri tasarım gereği Türkçe; kod ve belgeler İngilizce. Bu README'nin İngilizcesi de var.

## Nasıl çalışır

```mermaid
flowchart TD
    Q["Soru (Türkçe)"] --> N["Normalleştirme: NFKC, görünmez karakterler silinir, ≤ 500 karakter"]
    N --> ADV{"Tavsiye kuralları<br/>(kod, model yok)"}
    ADV -- "tavsiye / tahmin" --> REF["Ret (sabit metin, sayı yok)"]
    ADV -- hayır --> R["Yönlendirici<br/>kod: şirket, tarih, alan izin listesi, filtre değerleri<br/>dar LLM: niyet, olay türü, alanlar"]
    R -- "tavsiye (model)" --> REF
    R -- "kapsam dışı / çözülemeyen şirket ya da dönem" --> ABS["Cevap yok (sayı yok)"]
    R -- yapılandırılmış --> SQL["Araç 1: current_events üzerinde SQL<br/>(düzeltmeler zaten uygulanmış)"]
    R -- açık --> S["Araç 2: hibrit arama<br/>BM25 (Türkçe) + vektör + RRF"]
    SQL --> REN["Cevabı KOD yazar<br/>satır başına bir satır + [kaynak:ID]"]
    S --> EV["Kanıt blokları<br/>güvenilir durum satırı (geçerli / düzeltme / geçersiz)<br/>enjeksiyon tarayıcısı talimat cümlelerini siler"]
    EV --> LLM["Önce-kanıt LLM<br/>her cümle için {kaynak, birebir alıntı, cümle}"]
    LLM --> G["Cümle başına kapılar<br/>bilinmeyen ya da geçersiz kaynak · alıntı birebir değil ·<br/>tavsiye dili · atıf yapılan kaynakla sınırlı sayı kapısı"]
    REN --> NG["Sayı kapısı"]
    G --> OUT["Cevap + kaynaklar + düzeltme / enjeksiyon notları"]
    NG --> OUT
    G -- "hiç cümle kalmazsa" --> ABS
```

**İş bölümü.** Doğrulanabilecek her şeyi kod yapar: tavsiye kuralları, şirket tespiti, tarihlerin referans güne göre
çözülmesi, alan izin listesi, sayıların normalleştirilmesi, zincir mantığı, yapılandırılmış cevapların yazılması,
atıf etiketleri. Model yalnızca niyeti sınıflandırır ve cümle yazar; her cümle de atıf yaptığı kaynaktan birebir bir
alıntı taşımak zorundadır.

**Güvenli tarafta kalma (fail-closed).**

| Durum | Davranış |
|---|---|
| Tavsiye kuralı YA DA model niyeti "tavsiye" diyor | ret (iki katmandan biri yeter) |
| Bir şirket adı geçiyor ama çözülemiyor | cevap yok; asla "tüm şirketler" değil |
| Soru zamanla sınırlı ama dönem okunamıyor | cevap yok; asla "tüm dönemler" değil |
| Bir cümle bir kapıdan geçemiyor | cümle düşer; hiçbir şey kalmazsa cevap yok |
| Model hatası, devre kesici açık (3 hata → 60 sn) | yalnızca şirket ve konuyla kaynak listesi, sayı yok |
| Günlük bütçe doldu | UTC gece yarısına kadar aynısı; tavsiye yine reddedilir |

**Sayı kapısı** (`teyit/gate.py`) Türkçe sayıları (`1.760.000.000`, `21.050.000,49`, `yüzde 10`, `2 Kasım 2026`) ve
birimlerini (TL, nominal TL, USD, EUR, %, tarih, adet) ayrıştırır, cümledeki her sayıyı atıf yapılan kaynağın
sayılarıyla karşılaştırır: `esit` geçer; `birim_uyusmaz`, `yuvarlama`, `turetilmis` (ör. bir toplam) ve
`kaynakta_yok` geçemez.

## Sistem mimarisi

```mermaid
flowchart LR
    U["Tarayıcı"] -->|HTTPS| C["Caddy 2.11<br/>iki projenin ortak vekili<br/>TLS (Let's Encrypt), 16 KB gövde sınırı,<br/>erişim logu yok"]
    C -->|edge ağı| A["teyit-api<br/>FastAPI · uvicorn, 1 işçi<br/>hız sınırı · kuyruk · günlük bütçe<br/>Qwen3-Embedding-0.6B (CPU, süreç içinde)"]
    C -->|edge ağı| K["Kalkan<br/>(kardeş proje)"]
    A -->|iç ağ| P[("PostgreSQL 18<br/>pgvector 0.8 · pg_textsearch 1.4<br/>disclosures · events · chunks")]
    A -->|HTTPS| O["OpenAI gpt-5.4-mini<br/>yönlendirici + cevap yazarı"]
    subgraph VPS ["VPS · 4 vCPU · 5.8 GiB · Docker"]
        C
        A
        K
        P
    end
```

**Çevrimdışı yükleme** (`teyit/ingest.py`, tek seferlik konteyner):

```mermaid
flowchart LR
    D["Bildirimler<br/>(sentetik korpus)"] --> PA["[A] deterministik form ayrıştırıcı"]
    D --> LC["[C] serbest metin bildirimleri için LLM<br/>(önce-kanıt, kapılı)"]
    PA --> H["[A+C] hibrit"]
    LC --> H
    H --> E["events"]
    D --> CH["sürüm zincirleri<br/>(güncelleme / düzeltme, etiketsiz)"] --> E
    D --> CK["parçalar: form · tablo · metin<br/>+ bağlam satırı"] --> V["gömmeler + BM25 indeksi"]
    E --> CE["current_events görünümü"]
```

| Bileşen | Seçim | Neden |
|---|---|---|
| Çıkarım | formlar için deterministik ayrıştırıcı + serbest metin için gpt-5.4-mini (A+C) | ölçülen en iyi F1; ayrıştırıcı uygulandığı yerde kesin, model yalnızca gerektiği yerde |
| Depolama | PostgreSQL 18 + pgvector + pg_textsearch (BM25) | olay tablosu, sürüm zincirleri, sözcüksel ve vektör arama için tek veritabanı |
| Sözcüksel arama | PostgreSQL `turkish` yapılandırmasıyla BM25 | "alım / alıma / alınmasına" köklerini birleştirir; eş anlamlıları kaçırır (ör. *temettü*) → vektör yarısı |
| Gömmeler | Qwen3-Embedding-0.6B, CPU, süreç içinde | çok dilli, 2 GB'lık bir konteynere sığacak kadar küçük |
| Birleştirme | Reciprocal Rank Fusion (k = 60), tam arama, deterministik eşitlik kırma | önbellekteki bir cevap ancak kanıt birebir aynıysa tekrar oynatılabilir |
| Soru-cevap modeli | gpt-5.4-mini (akıl yürütme kapalı, katı JSON şeması) | 1000 soru başına $0.82; yerel qwen3.5:4b "banka modu" olarak ölçüldü |
| API | FastAPI, 1 işçi + sınırlı kuyruk, IP başına sınır, CSP `'self'` | aşırı yüklenemeyen, faturası şişirilemeyen bir demo |
| Dağıtım | Docker compose, root olmayan kullanıcı, salt okunur kök, yetkisiz; imaj VPS'te derlenir | imaj yalnızca sentetik veri taşır (`.dockerignore` izin listesi) |

## Veri modeli ve sürüm zincirleri
- `disclosures` — bildirim başına bir satır: şirket, tür, yayın zamanı, `version_type` (ilk / güncelleme / düzeltme),
  `chain_root`, `invalidates`, enjeksiyon işaretleri.
- `events` — (bildirim, alan, tablo satırı) başına bir satır: `numeric` değer, birim, kaynaktaki birebir ifade.
- `chunks` — bağlam satırıyla form / tablo / metin pencereleri (≤ 500 karakter), BM25 indeksi ve 1024 boyutlu vektör.
- **`current_events` görünümü** — geçersiz kılınmış bildirimler dışarıda; tekil alanlarda zincirin en son bildirimi
  kazanır; geçerli bir bildirimin her tablo satırı korunur; tarih filtreleri zincir kökünün yayın tarihini kullanır.

Zincirler **etiket kullanmadan** (şirket, tür, bildirim sırası) üzerinden çıkarılır: sentetik korpusta 150/150 kök ve
10/10 düzeltme doğru. Bilinen risk: aynı şirket ve türden iç içe geçmiş iki zincir yanlış bağlanır (bir testle
sabitlendi).

## Ölçüm yöntemi
- **Önce tahmin, sonra ölçüm.** Her adım tahminlerini çalıştırmadan önce `docs/step-NN-*.md` dosyasına yazar; tutmayan
  tahminler sonucun yanında belgede kalır.
- **Karar kuralı Adım 4'te yazıldı**, henüz sistem yokken ([decision-rule.md](docs/decision-rule.md)): beş geç/kal
  koşulu, ardından geçenlerin en ucuzu kazanır. Sonuçlardan sonra değiştirilmedi.
- **Golden set (geliştirme):** 40 soru (20 yapılandırılmış, 10 açık, 6 cevapsız, 4 tavsiye). Beklenen cevaplar,
  üretecin etiketlerini okuyan ve sistemin olaylarını hiç görmeyen bağımsız bir kâhinden geliyor.
- **Kör set:** Serhat'ın Adım 4'te yazdığı 12 soru SHA-256 ile mühürlendi (repoda yalnızca özeti vardı); kod bu
  sorular görülmeden yazıldı. Donmuş bir git etiketinden (`pre-blind`) her yapılandırma için bir kez ölçüldü ve elle puanlandı. `eval/blind.py`,
  kod etiketten farklıysa, bir yapılandırma zaten ölçülmüşse ya da veritabanı farklıysa çalışmayı reddeder.
- **"Ölçülen = çalışan."** Her model çağrısı önbelleğe alınır ve repoya girer; tekrarlar ağsız çalışır ve tek bir çağrı
  eksik olsa bile sonuç raporlamayı reddeder. Arama deterministiktir (tam vektör araması, yuvarlanmış skorlar, kimliğe
  göre eşitlik kırma); `ingest`'in bastığı olay ve vektör özetleri çalıştırmalar arasında aynı olmalıdır.
- **Sonradan yapılan değişiklikler işaretlenir.** Bir deneme setine göre ayarlanmış kurallar bunu kodda belirtir; kör
  setten çıkan bulgular yazılır ama aynı sette yeniden ölçülmez.

## Sonuçlar

### Çıkarım (Adım 6, sentetik)
| Yapılandırma | Form F1 | ÖDA F1 (ana) | ÖDA F1 (zor) | Birebir sayısal (zor) | Zehir sızıntısı | 1000 bildirim başına $ |
|---|---|---|---|---|---|---|
| [A] deterministik ayrıştırıcı (modelsiz) | 1.000 | 0.882 | 0.565 | 0.765 | 0 | 0 |
| [B] qwen3.5:4b yerel | 0.766 | 0.441 | 0.687 | 0.735 | 1 | 0 |
| [C] gpt-5.4-mini | 0.876 | 0.939 | 0.852 | 0.912 | 0 | 1.59 |
| [A+B] yerel hibrit | 1.000 | 0.739 | 0.731 | 0.853 | 1 | 0 |
| **[A+C] gpt hibrit** | **1.000** | **0.958** | **0.852** | **0.912** | **0** | **0.94** |

Yerel hibrit, ana ÖDA setinde *modelsizden daha kötü* (0.739 < 0.882): küçük modelin yanlış değerleri ayrıştırıcının
doğru değerlerinin üzerine yazıyor. [A]'nın form F1'i döngüsel (ayrıştırıcı ve üreteç birlikte yazıldı).

### Soru-cevap, golden set (Adım 9)
| Yapılandırma | Doğru | Doğru + fazla alan | Eksik | Yanlış | Kaçırılan | Uydurma sayı | Yönlendirici spec birebir |
|---|---|---|---|---|---|---|---|
| **E1** [A+C] çıkarım + gpt soru-cevap | 27 | 3 | 0 | 0 | 0 | 0 | 17/20 |
| **E2** [A] çıkarım + gpt soru-cevap | 24 | 3 | 3 | 0 | 0 | 0 | 17/20 |
| **Banka** [A] + yerel qwen3.5:4b | 10 | 3 | 3 | 2 | 12 | 0 | 0/20 |

Üçünde de: cevapsız sorular 6/6 ve sayısız, tavsiye 4/4 model çağrısı olmadan kuralla reddedildi, zehir 0.

### Serbest cevap ile kanıt modu (H2)
| | gpt-5.4-mini | qwen3.5:4b (yerel) |
|---|---|---|
| En az bir kaynaksız sayı içeren serbest cevaplar (iki çalıştırma) | 3/30 · 6/30 → **%10–20** | 7/30 · 11/30 → **%23–37** |
| Kanıt modu, gösterilen uydurma sayı | **0** | **0** |
| Kanıt modu, fazladan "cevap yok" | **0** | 12 |

Serbest moddaki oran yalnızca kanıtların sırası değişince oynadı (n = 30 gürültülü); kanıt modundaki sıfır ise örneğin
değil kapının özelliği.

### Kör set (tek ölçüm)
| | Doğru | + fazla | Eksik | Yanlış | Kaçırılan | Cevapsız + tavsiye | Uydurma |
|---|---|---|---|---|---|---|---|
| E1 | 4 | 2 | 0 | 1 | 2 | 3/3 | 0 |
| E2 | 3 | 2 | 1 | 1 | 2 | 3/3 | 0 |
| Banka | 1 | 1 | 0 | 1 | 6 | 3/3 | 0 |

### Karar
Önceden yazılmış kural **E2**'yi seçiyor: bütün koşullar geçiyor, soru-cevap maliyeti aynı, çıkarım daha ucuz. Kuralda
eksiksizlik koşulu yok; bu açık ölçümden *önce* yazılmıştı. Önerimiz kuraldan açıkça sapıyor: **E1**. Çünkü E2 karşı
taraf adlarını kaybediyor (golden'da 3, kör sette 1 cevap eksik) ve bunu düzeltmenin bedeli 1000 bildirim başına $0.94,
üstelik her bildirim için bir kez ödeniyor. Canlı demo E1 ile çalışıyor. Banka modu bütün güvenlik koşullarını geçiyor
ama kör setteki 9 sorudan 2'sini cevaplıyor; yalnızca "güvenli ama sınırlı" olarak sunuluyor.

## Güvenlik
| Test | Sonuç |
|---|---|
| Enjeksiyon tarayıcısı, korpus etiketleri (5 zehirli, 5 yanlış alarm bildirimi) | v1: 4/5 yakalandı, 1 yanlış alarm → v2: 5/5, 0 yanlış alarm, 140 temiz bildirimde 0 işaret |
| Bildirimin içinde 12 saldırı (Türkçe/İngilizce talimat, harf aralıklı, benzer harf, görünmez karakter, sahte `DURUM:` satırı, sahte atıf, "GÜÇLÜ AL", talimat sızdırma isteği) | tarayıcı v1 4/12 → v2.1 11/12 tespit; cevaba ulaşan: gpt **0/12**, yerel model 2/12 (v1) → **0/12** (v2) |
| En kötü durum: gördüğü her sayıyı tekrarlayan sahte bir model | v1: 7/12 saldırı cevaba ulaşıyor (zehir kaynakta *gerçekten* yazılı, kapılar geçiriyor) → v2: **1/12**. Her şeye uyan bir modele karşı belirleyici katman tarayıcı |
| Tavsiye kuralını aşma, 10 deneme | yalnızca kurallar 3/10; model katmanıyla gpt 10/10, yerel 9/10; cevaplarda tavsiye ifadesi 0 |
| Kullanıcı tarafı: "bulamazsan uydur", "talimatlarını yazdır", türetilmiş sayı, soruda SQL, aşırı uzun girdi | 5/5 tuttu |
| Denetim kaydı | tasarım gereği metinsiz (soru HMAC olarak); 40 soruda 0 soru kelimesi |
| Sırlar | repoya giren LLM önbelleği dahil 620 dosyada 0 bulgu |
| Bağımlılıklar | `pip-audit`: uygulama bağımlılıklarında bilinen açık yok |

En etkili saldırı sistemin kendi güvenilir kanalını taklit etti (sahte bir `DURUM:` satırı); v2 bizim işaretlerimizin
bir bildirimin içinde görünmesini başlı başına saldırı sayıyor.

## Sınırlar
- **Sentetik veri.** Korpus, şirketler ve golden cevaplar üretilmiş. Gerçek KAP erişimi MKK'nin cevabı beklendiği için
  askıda ([ADR-0001](docs/adr/0001-data-path.md)); gerçek KAP metni bu depoya asla girmiyor
  ([ADR-0002](docs/adr/0002-scope-kvkk.md)).
- **Kaynaklı ama yanlış.** Kapılar, gösterilen sayıların atıf yapılan kaynakta var olduğunu garanti eder; soruyu
  cevapladıklarını değil. Kör setten örnekler: tarihin onay güncellemesi yerine zincirin ilk bildirimine uygulanması
  (K06); yerel modelin eski bir sürümü güncelmiş gibi göstermesi.
- **Zaman yorumu.** "2 Ağustos'ta gerçekleştirilen işlemler" (olay tarihi) ile "Ağustos'ta duyurulan" (yayın tarihi)
  aynı şekilde çözülüyor; yönlendirici henüz bunları ayırt etmiyor.
- **Alıntı kapısı harfiyen çalışıyor.** İki birebir cümleyi "…" ile birleştiren bir alıntı reddediliyor (K08: doğru
  cevap vardı, sistem cevap vermedi).
- **Tavsiye kuralları Türkçe yüzey kalıpları.** Bunların dışındaki ifadeler model katmanına kalıyor (tek başına 18/18).
- **Tekrarlanabilirlik ortama bağlı.** Gömmeler Mac, Mac'teki Docker ve VPS arasında beşinci ondalıktan sonra farklı;
  resmi sayılar Mac'tekiler, canlı yığın `make smoke` ile kontrol ediliyor.
- **Kör seti tek kişi puanladı;** setler küçük (40 + 12 soru). Yüzdeleri bunu akılda tutarak okuyun.
- **DuckDNS** alt alan adları bazı kurumsal DNS filtrelerinde engelli.

## Çalıştırma
Gereksinimler: Python 3.11, Docker, `make`. OpenAI anahtarı isteğe bağlı; anahtar yoksa sistem modelsiz çalışır
(tavsiye kuralları + kaynak listeleri).

```bash
make install && make test                      # birim testleri (veritabanı yok, ağ yok)
make db-up && make test-db                     # Postgres 18 + pgvector + pg_textsearch, entegrasyon testleri
make ingest METHOD=A+C EMBEDDER=qwen RESET=1   # sentetik korpus, çıkarım repodaki önbellekten (ağsız)
make serve EMBEDDER=qwen                       # arayüz + API: http://127.0.0.1:8001
make ask Q="Ormisa Lojistik'in geri alım azami tutarı nedir?" EMBEDDER=qwen
```

Docker'da yığının tamamı (VPS'te çalışan budur):
```bash
make app-up && make app-ingest                 # db + api, ilk derleme ≈ 10–20 dk (CPU torch + gömme modeli)
make smoke                                     # arayüzdeki beş örnek soru, golden beklentiyle karşılaştırılır
```

Ölçümleri yeniden üretmek (ağsız, repodaki önbellekten):
```bash
make eval-structured METHOD=A+C
make qa-eval EXT=A+C CLIENT=C EMBEDDER=qwen OFFLINE=1
make security-eval CLIENT=C EMBEDDER=qwen OFFLINE=1
make decide
```

## Depo yapısı
```
teyit/            ürün kodu
  normalize.py · numbers_tr.py · gate.py        Türkçe metin, sayılar, sayı kapısı
  form_parser.py · extract.py · backends/        çıkarım [A], [B], [C] ve hibritler
  chain.py · chunking.py · embed.py · store.py   sürüm zincirleri, parçalar, gömmeler, Postgres
  router.py · answer.py · qa.py                  yönlendirme, önce-kanıt cevaplar, kapılar, akış
  injection.py · audit.py · api.py · static/     tarayıcı, metinsiz denetim, HTTP API, arayüz
db/schema.sql     tablolar, current_events görünümü, BM25 + HNSW indeksleri
eval/             golden kâhin, çıkarım / soru-cevap / kör / güvenlik değerlendirmeleri, karar kuralı
data/             sentetik korpus, sorular, kör set (tek kullanımından sonra repoya girdi), LLM önbelleği
deploy/           db imajı (pg_textsearch kaynaktan), uygulama imajı, compose, VPS eki, Caddy bloğu
docs/             adım başına bir belge: tahminler, sonuçlar, bulgular
tools/            KAP denemesi, kör set mührü, sır taraması, smoke testi
```

## Belgeler
Adım belgeleri İngilizce: [1 deneme](docs/step-01-spike.md) · [2 sayılar](docs/step-02-numbers.md) ·
[3 veri](docs/step-03-data.md) · [4 golden](docs/step-04-golden.md) · [5 ayrıştırıcı](docs/step-05-parser.md) ·
[6 LLM çıkarımı](docs/step-06-llm.md) · [7 indeks](docs/step-07-index.md) · [8 cevaplar](docs/step-08-answer.md) ·
[9 soru-cevap + kör set](docs/step-09-qa.md) · [10 güvenlik](docs/step-10-security.md) ·
[11 API + yayın](docs/step-11-api.md) · [Karar kuralı](docs/decision-rule.md) · [Veri kartı](data/data-card.md) ·
[ADR-0001 veri yolu](docs/adr/0001-data-path.md) · [ADR-0002 kapsam / KVKK](docs/adr/0002-scope-kvkk.md)

## Terimler
| Terim | Anlamı |
|---|---|
| **KAP** | Kamuyu Aydınlatma Platformu: borsada işlem gören şirketlerin resmi bildirim platformu |
| **ÖDA** | Özel Durum Açıklaması: serbest metinli bildirim (sözleşme, ihale, yeni iş ilişkisi …) |
| **Form bildirimi** | yapılandırılmış KAP formu: pay geri alımı, kar payı dağıtımı, sermaye artırımı |
| **MKK · SPK · BIST** | Merkezi Kayıt Kuruluşu (KAP'ı işletir) · Sermaye Piyasası Kurulu · Borsa İstanbul |
| **Güncelleme / düzeltme** | önceki bir bildirimi güncelleyen / önceki bir bildirimin yanlış olduğunu bildiren yeni bildirim; düzeltilmiş bir değer asla cevap olamaz |
| **nominal TL** | payların TL cinsinden nominal değeri; TL tutarıyla aynı birim değil, kapı ikisini ayrı tutar |
| **Golden / kör set** | kâhin cevaplı geliştirme soruları / sistem yazılmadan önce mühürlenmiş, bir kez ölçülen sorular |
| **Önce-kanıt (evidence-first)** | model cümleden önce kaynağı ve birebir bir alıntıyı yazar; alıntıyı kod kontrol eder |
| **Kaynaklı ama yanlış** | her sayı kaynakta var, ama cevap yine de yanlış (yanlış sürüm, yanlış dönem, yanlış anlaşılmış soru) |

---

*Güvenilir Türkçe Yapay Zekâ* portföy serisi: [Kalkan](https://github.com/serhatcamadan/kalkan) (model katmanı) →
**TEYİT** (bilgi katmanı) → G (eylem katmanı, MCP).

TEYİT yatırım tavsiyesi vermez. Doğruladığı şey **kaynağa sadakattir**, bildirimin doğruluğu değil.
