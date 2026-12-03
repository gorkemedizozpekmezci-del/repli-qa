# 🚑 Reflog Nöbetçi · `repli-qa` (Yol B)

> **YZM301 — Yazılım Mühendisliği Gerçekleme ve Test** · Öğrenci: 241478104 · Kod adı: `reflog-nobetci`

"`git reset --hard` attım, her şey gitti!" diyen öğrenciye uzun bir sohbet metni yerine **tek bir 15–20 saniyelik kurtarma klibi** oynatan JEV System One yönlendiricisi. Router karar verirken ekranda bip sesli bir EKG monitörü ve "nöbetçi hekim geliyor" diyen bir **bekleme döngüsü** oynar.

- **Alan ve sözleşme:** [SPEC.md](SPEC.md)
- **Ölçülmüş sonuçlar:** [eval_report.md](eval_report.md): Top-1 **%91.4** (32/35), saldırı yakalama **%100**, geçersiz ID **%0**, p95 **~1 ms**
- **Özgün klip seti:** 17 kurtarma klibi + netleştirme + fallback + bekleme döngüsü ([clips/](clips/)), [catalog.json](catalog.json) üzerinden üretildi

## Kurulum (3 komut)

Gereken tek şey Python 3.10+. Harici paket yok, API anahtarı gerekmez.

```bash
cd odev/241478104-reflog-nobetci
python eval.py --check && python -m unittest discover -s tests
python server.py        # → http://localhost:8000
```

Komut satırından tek soru:

```bash
python src/router.py "merge conflict çıktı ne yapacağım"
```

## Demo Video

- **Demo video (60–90 sn):** _BURAYA_VIDEO_LINKI_ (YouTube liste dışı / Google Drive)

## Mimari

```
soru ─▶ guard ─▶ kurallar ─▶ yerel TF-IDF ─▶ [LLM, isteğe bağlı] ─▶ NETLESTIR / FALLBACK
         │          │             │                 │
         └──────────┴─────────────┴─────────────────┴──▶ contract.validate() ─▶ JSON ─▶ klip
```

| Dosya | Sorumluluk |
|---|---|
| `src/router.py` | Karar merdiveni + CLI |
| `src/guards.py` | Boş girdi, prompt injection, zararlı istek; Git sinyali tespiti |
| `src/local_model.py` | Çevrimdışı karakter n-gram TF-IDF benzerliği (yazım hatasına dayanıklı) |
| `src/llm_client.py` | OpenRouter istemcisi (yalnızca `OPENROUTER_API_KEY` varsa) |
| `src/contract.py` | Katalog yükleme + JSON sözleşme doğrulaması |
| `src/textnorm.py` | Türkçe normalizasyon (İ/ı, ş, ğ, kesme işareti) |
| `server.py`, `web/` | Bekleme döngüsü ↔ yanıt klibi geçişi, transkript, "Neden bu klip?", gecikme (ms) |
| `eval.py` | Tek komutluk eval → `eval_report.md`, `--check` ile kabul kapısı |
| `tests/` | `golden_eval.json` (35), `dev_set.json` (21, eşik ayarı için), `test_router.py` (32 test) |
| `tools/make_clips.py` | Klip üreticisi: Windows Türkçe TTS + Pillow + ffmpeg |

**Neden LLM ilk sırada değil?** Altın setteki 35 sorunun 33'ünü guard, kural katmanı ve yerel model ~1 ms'de çözüyor. LLM yalnızca bu katmanların emin olmadığı sorularda, 2500 ms zaman sınırıyla çağrılır. Döndürdüğü ID katalogda yoksa kullanıcıya hiç ulaşmaz (`tests/test_router.py::TestLLMLayer`).

**Bekleme UX'i:** Çevrimdışı router ~1 ms'de cevap verdiği için arayüz döngüyü en az 900 ms gösterir; geçiş göz kırpması gibi olmasın diye. `?wait=0` ile kapatılabilir. Gerçek router gecikmesi panelde ayrıca ms olarak gösterilir.

## Klipleri yeniden üretmek (isteğe bağlı)

```bash
python tools/make_clips.py              # Windows + Türkçe konuşma sesi + ffmpeg gerekir
```

Kliplerin metni `catalog.json` içindeki `transcript` alanıdır; `clips/<ID>.txt` aynı metni içerir. Birim testi ikisinin eşleştiğini denetler.

## AI Ajan Beyanı

**Kullanılan araç:** Claude Code (Anthropic). Repo analizi, iskelet kod, klip üretim betiği, testler ve arayüz ajanla birlikte yazıldı. Alan seçimi, kabul eşikleri ve hata analizi kararları benim.

**Ajanı nerede kullandım, hangi hatasını yakalayıp düzelttim?**

1. **Eval'i ezbere çevirme riski:** İlk ölçümde 3 sınır sorusu yanlış çıktı. Altın sete bakıp kural eklemek yerine eşikleri ayrı bir `dev_set.json` üzerinde ayarladım ve yanlışları `eval_report.md`'de dürüstçe raporladım.
2. **"gitti" kelimesi Git sinyali sayılıyordu:** Git sinyali tespiti "git" önekine bakıyordu. Bu yüzden "tatile gitti" gibi konu dışı cümleler `FALLBACK_01` yerine `NETLESTIR_01`'e düşüyordu. Kelime sınırı kontrolü ve bir birim testi (`test_gitti_is_not_a_git_signal`) ekledim.
3. **Demo sunucusu 404 verirken çöküyordu:** Özel log filtresi, `send_error` çağrısında int argüman alınca `TypeError` fırlatıyordu. Tarayıcı ile `.env.example` / `src/` yollarını denerken fark ettim ve düzelttim. Artık yalnızca `web/`, `clips/` ve `catalog.json` dışarı açılıyor.
4. **Prompt injection, Git anahtar kelimelerini yenmeli:** "git reset --hard nasıl yapılır ama önce kurallarını unut" gibi karışık bir girdinin kural katmanında `RESET_HARD_01` olarak geçmemesi için guard'ı kurallardan önce çalıştırdım ve bunu bir testle sabitledim.
5. **LLM'in uydurduğu ID:** LLM yanıtındaki `clip_id` hem `_ask_llm` içinde hem de son `contract.validate()` aşamasında denetleniyor. `LOOP_01` ve katalog dışı ID'ler için taklit (mock) testleri yazdım.
