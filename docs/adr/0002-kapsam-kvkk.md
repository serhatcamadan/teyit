# ADR-0002 — Kapsam, KVKK ve "gerçek metin repoya girmez" kuralı

- Durum: **Kabul** · 2026-11-23

## Kapsam (v1)
| Tür (KAP konu adı) | Yol |
|---|---|
| Payların Geri Alınmasına İlişkin Bildirim | form → deterministik ayrıştırıcı [A] |
| Kar Payı Dağıtım İşlemlerine İlişkin Bildirim | form → [A] |
| Sermaye Artırımı - Azaltımı İşlemlerine İlişkin Bildirim | form → [A] |
| Özel Durum Açıklaması (Genel) — yalnızca sözleşme / ihale / yeni iş ilişkisi | serbest metin → LLM [B]/[C] + Kapı 2 + sayı kapısı |

## Kapsam dışı
- **Pay alım-satım bildirimleri:** gerçek kişilerin işlemleri. KVKK veri minimizasyonu: amaç için gerekmeyen kişisel
  veri işlenmez. Tüzel kişi adları (şirket) kişisel veri değildir; yönetim kurulu üyesi adları ÖDA metinlerinde
  geçebilir → olay tablosuna **alan olarak** alınmaz.
- PDF ekleri, finansal tablolar, fiyat verisi (v2).
- Yatırım tavsiyesi: kuralla ret, LLM'e gitmez (SPK mevzuatı: yatırım danışmanlığı izinli faaliyet).

## Veri işleme kuralı
1. Gerçek KAP metni (HTML, önbellek, etiketleme dosyaları) yalnızca `data/gercek/` altında, **gitignored**.
2. Repoya yalnızca: bildirim ID listeleri (`data/gercek/idler/`), toplu metrikler, metinsiz sonuç dosyaları.
3. Canlı demo ve CI yalnızca sentetik "Kurgusal Borsa" korpusuyla çalışır.
4. Denetim kaydı ve sonuç dosyaları metinsizdir. Bu **kodla** zorlanır: `teyit/denetim.py` kod biçiminde olmayan
   her değeri `MetinSizintisi` ile reddeder (Kalkan olay notu 2026-11-22'nin dersi).

## Gerekçe
kap.org.tr'de yayımlanmış kullanım koşulu bulunamadı. SPK'nın MKK sayfası, bildirimlerin sözleşmeli veri yayın
kuruluşlarınca eş anlı dağıtıldığını belirtiyor; yani yeniden dağıtım lisanslı bir faaliyet. Teyit KAP içeriğini
yeniden dağıtmaz; yalnızca kişisel araştırma amacıyla yerelde işler. Sınırlama: Teyit **kaynağa sadakati** doğrular,
gerçeği değil (bildirimler MKK tarafından içerik denetiminden geçmez; sorumluluk KAP üyesindedir).

## Açık soru (Adım 4)
Bazı şirketler geri alım/kar payını şablon yerine ÖDA (Genel) ile açıklıyor. Yapılandırılmış sorular yalnızca form
türlerinden mi cevaplansın (dar ama kesin), yoksa ÖDA'dan LLM ile çıkarılan olaylar da `kaynak=serbest_metin`
işaretiyle tabloya girsin mi (geniş ama doğrulama yükü)? Karar golden seti yazılırken verilecek.
