# TEYİT · Makefile                                                        v1.5 · 2026-11-24
# v1.1: hedefler .venv/bin/ programlarını doğrudan çağırır (etkinleştirme gerekmez); kap-tani eklendi.
VENV := .venv/bin
UA   := TeyitArastirma/0.1 (kisisel portfolyo; istekler arasi >=2 sn; github.com/serhatcamadan/teyit)

.PHONY: kur test lint spike spike-temizle kap-tani sentetik golden goster kor-muhurle kor-dogrula eval-cikarim sentetik-zor olcum-A olcum-B olcum-C-kuru olcum-C ablasyon
kur:            ## sanal ortam + geliştirme bağımlılıkları
	python3 -m venv .venv && $(VENV)/pip install -q -e ".[dev,api]"
test:
	$(VENV)/python -m pytest -q
lint:
	$(VENV)/ruff check .
spike:          ## Adım 1: KAP erişim spike'ı (≈25 istek, ≥2 sn aralık). Çıktı: docs/spike-01-olcum.json (metinsiz)
	$(VENV)/python tools/spike_kap.py --gun 14 --tur-basina 5 --butce 40
spike-temizle:  ## yerel önbelleği sil (bir sonraki spike ağa yeniden çıkar)
	rm -rf data/gercek/onbellek data/gercek/_spike
kap-tani:       ## robots.txt'ye TEK istek: durum kodu + yönlendirme hedefi (gövde yazılmaz)
	@test ! -e data/gercek/KAP_DURDURULDU || { echo "DUR: data/gercek/KAP_DURDURULDU var (MKK yanıtı bekleniyor)"; exit 1; }
	@curl -sS -o /dev/null --max-time 20 -A "$(UA)" -w "www  → %{http_code} %{redirect_url}\n" https://www.kap.org.tr/robots.txt; \
	sleep 2; \
	curl -sS -o /dev/null --max-time 20 -A "$(UA)" -w "apex → %{http_code} %{redirect_url}\n" https://kap.org.tr/robots.txt
sentetik:       ## Adım 3: "Kurgusal Borsa" korpusu (deterministik, tohum 2026) → data/sentetik/
	$(VENV)/python -m teyit.sentetik --tohum 2026 --adet 150
golden:         ## Adım 4: golden soruların beklenen cevaplarını kâhinden derle → data/sorular/golden.jsonl
	$(VENV)/python -m eval.altin
goster:         ## korpusu oku: make goster | make goster S=ZEYRQ | make goster S=9000079
	@$(VENV)/python tools/korpus_goster.py $(S)
kor-muhurle:    ## kör seti mühürle (bir kez)
	$(VENV)/python tools/kor_muhurle.py muhurle
kor-dogrula:    ## Adım 9: ölçümden önce mühür kontrolü
	$(VENV)/python tools/kor_muhurle.py dogrula
Y ?= A
K ?= ana
ALT ?= hepsi
eval-cikarim:   ## çıkarım ölçümü: make eval-cikarim Y=A+C K=zor ALT=hepsi  (sonuç metinsiz, eval/results/)
	$(VENV)/python -m eval.cikarim --yontem $(Y) --korpus $(K) --alt $(ALT)
olcum-A:        ## [A] ana (tam + c-alt) + zor
	$(VENV)/python -m eval.cikarim --yontem A --korpus ana
	$(VENV)/python -m eval.cikarim --yontem A --korpus ana --alt c-alt
	$(VENV)/python -m eval.cikarim --yontem A --korpus zor
olcum-B:        ## [B] + [A+B] yerel, C ile AYNI alt küme (101 çağrı) (Ollama açık olmalı: ollama serve; ollama pull qwen3.5:4b) — ücretsiz
	$(VENV)/python -m eval.cikarim --yontem B --korpus ana --alt c-alt
	$(VENV)/python -m eval.cikarim --yontem B --korpus zor
	$(VENV)/python -m eval.cikarim --yontem A+B --korpus ana --alt c-alt
	$(VENV)/python -m eval.cikarim --yontem A+B --korpus zor
olcum-C-kuru:   ## [C] önce maliyet tahmini (API'ye gitmez)
	$(VENV)/python -m eval.cikarim --yontem C --korpus ana --alt c-alt --kuru
	$(VENV)/python -m eval.cikarim --yontem C --korpus zor --kuru
olcum-C:        ## [C] + [A+C] (OPENAI_API_KEY gerekli; ~$0.20; A+C önbellekten → ek maliyet yok)
	$(VENV)/python -m eval.cikarim --yontem C --korpus ana --alt c-alt
	$(VENV)/python -m eval.cikarim --yontem C --korpus zor
	$(VENV)/python -m eval.cikarim --yontem A+C --korpus ana --alt c-alt
	$(VENV)/python -m eval.cikarim --yontem A+C --korpus zor
ablasyon:       ## ablasyon tablosu (eval/results/*.json)
	@$(VENV)/python -m eval.ablasyon
sentetik-zor:   ## Adım 6: 20 bildirimlik zor ÖDA alt kümesi → data/sentetik/zor/
	$(VENV)/python -m teyit.sentetik --tohum 2026 --zor
