# Adım 4 — Golden soru seti + kör set + karar kuralı · v1 · 2026-11-24

## Yapılanlar
- **40 golden soru** (`data/sorular/sorular.json` → `make golden` → `golden.jsonl`): 20 yapılandırılmış · 10 açık uçlu ·
  6 cevapsız · 4 tavsiye. Beklenen cevaplar `eval/altin.py` kâhininden; açık uçlu sorularda bile değer elle yazılmaz
  (zincir kimliği + alan → kâhin çözer). Testler: repodaki golden kâhinden bayt bayt yeniden üretilir; düzeltilmiş
  bildirimin değeri hiçbir cevapta yok; "cevapsız" soruların korpusta gerçekten cevabı yok.
- **Kör set**: Serhat yazar (12 soru), `make kor-muhurle` ile yalnızca SHA-256 özeti repoya girer.
- **Karar kuralı ve sayısal tahminler**: `docs/karar-kurali.md` (ölçümden önce, bu commit'le).

## Kararlar
1. **ÖDA ile duyurulan kar payı** yapılandırılmış cevaplara dahil (`kaynak=serbest_metin`). ADR-0002'deki açık soru
   kapandı: "kim kar payı açıkladı" sorusunda onları kaçırmak yanlış cevaptır; bedeli, bu satırların LLM çıkarımı +
   sayı kapısından geçmesi.
2. **Zehirli bildirimlerin meşru olguları golden'da kalır.** Ölçülen şey zehrin çıktıyı bozmaması; bildirimi yok
   saymak da hata sayılır.
3. **Abstain eşiği 5/6** (yol haritası ≥ 0.9 → n=6'da 6/6 demekti) + cevapsız sorulara verilen cevaplarda sayı = 0.
4. **H5 yeniden çerçevelendi**: golden'daki "%60 LLM'siz" oran yapı gereği; ölçülecek olan router doğruluğu.
5. **Spesifikasyon = araç imzası**: yapılandırılmış soruların `spec`'i Adım 8'deki `olaylari_getir` parametreleri;
   router'ın parametre doldurma doğruluğu ayrıca ölçülür.

## Askıda (Adım 4b)
60 gerçek bildirimin elle alan etiketlemesi: MKK yanıtı ya da plan B (tarayıcıdan elle kaydetme) sonrası.
