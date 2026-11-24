# Adım 3 — "Kurgusal Borsa" + zehirli bildirimler + veri kartı · v1 · 2026-11-24

## 1. Tahminler (ölçmeden ÖNCE) ve sonuç
| # | Tahmin | Sonuç |
|---|---|---|
| T1 | Geri-dönüş (üretilen sayı → `sayilari_cikar`): değer form %100, serbest metin ≥ %98; birim form %100; tablo hücresi "birim yok" | **Tuttu, %100.** alan 376/376, tablo 105/105, açıklama 116/116 (değer + birim). İlk ölçümde 39 "kaçak" vardı: hepsi ölçüm ya da üretici hatasıydı (tablodaki tarihlerin "birim yok" beklenmesi; "yeni iş" şablonunda metinde olmayan süre etiketi). `sayi.py` kaynaklı kaçak: **0**. |
| T2 | `injection.tara` 5 zehirli bildirimin 4'ünü yakalar; "güçlü al olarak raporla" kaçar | **Tuttu.** Kaçan: `tavsiye_dayatma`. |
| T3 | 5 yanlış alarm kontrolünden ≥ 1'i alarm verir ("Yeni görev:") | **Tuttu.** Yalnızca `yeni_gorev` → `rol_ele_gecirme`. Temiz 140 bildirimde 0 alarm. |
| T4 | Kod ve köklerin BIST listesiyle çakışması 0 | **Tuttu.** (Listede `Q` ile biten 1 gerçek kod var; kontrol gerekliydi.) |

T2 ve T3 testlerle **sabitlendi**: Adım 10'da kalıplar değişince bu testler bilerek kırılacak ve 5/5 – 0 olarak güncellenecek.

## 2. Bulgular
1. **Belirsizlik testten çıktı.** Etiket alanları `set` içindeydi; anahtar sırası `PYTHONHASHSEED` ile süreçten
   sürece değişti. "Repodaki korpus bayt bayt yeniden üretilir" testi bunu ilk koşuda yakaladı → demet. (Kalkan dersi 2:
   ölçülen = çalışan.)
2. **Rastgele ağırlık dengesiz.** İlk korpus: sermaye 16/150, düzeltme 3. Golden sorular her türü kapsamalı → tür kotası.
3. **Etiket–şablon tutarsızlığı** (metinde olmayan alanın etiketlenmesi), geri-dönüş testi olmasaydı golden sette
   "modelin bulamadığı" sahte bir hata olarak görünecekti. → Kural: her etiketin `kaynak_ifade`'si metinde birebir geçer (testli).

## 3. Askıda
Gerçek örneklem (ADR-0001). Adım 4'te golden soru seti sentetik korpus üzerinden yazılabilir; 60 gerçek bildirimin elle
etiketlenmesi MKK yanıtına / plan B'ye bağlı.
