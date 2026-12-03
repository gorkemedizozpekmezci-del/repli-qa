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

- **Demo video (81 sn):** [demo.mp4](demo.mp4)
  - Giriş kartı → canlı arayüzde 4 soru (kural katmanı, yerel model, yazım hatası, prompt injection) → gerçek `eval.py --check`, birim testi ve CI çıktıları.
  - Arayüz, headless Edge'de DevTools Protocol ile kaydedildi. Bekleme döngüsü görünsün diye videoda `?wait=2600` kullanıldı (varsayılan 900 ms); paneldeki router gecikmesi gerçek değerdir.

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

**Kullanılan araç:** Claude Code (Anthropic). Repo analizi, router kodu, klip üretim betiği, testler, arayüz ve demo videosu ajanla birlikte üretildi. Alan (Yol B), API anahtarı olmadan çalışma şartı ve teslim kararları benim.

**Ajanın hangi hatasını yakaladım / hangi kararı ben verdim?**

1. **Demo videosu:** Ajan, 60–90 sn demo videosunu benim kaydetmem gerektiğini söyledi. Klipleri zaten TTS + ffmpeg ile ürettiğini hatırlatıp videoyu da üretebileceğini söyledim; video headless tarayıcı kaydı + gerçek klip sesleriyle üretildi.
2. **Kod adı çakışması:** PR öncesi kontrolde aynı sınıftan bir öğrencinin aynı alan ve aynı kod adıyla (`git-acil-servis`) PR açtığı görüldü. Kopya şüphesi doğmasın diye kod adını `reflog-nobetci` olarak değiştirme kararını verdim; klipler yeni markayla yeniden üretildi.
3. **Eval'i ezbere çevirmeme:** İlk ölçümde 3 sınır sorusu yanlış çıktı. Altın sete bakıp kural eklemek yerine yanlışların olduğu gibi raporlanmasını onayladım; eşikler ayrı `dev_set.json` üzerinde ayarlandı (`eval_report.md` → Yorum).

**Ajanın kendi testleri ve tarayıcı denemeleriyle yakalanıp düzeltilen hatalar:**

4. **Sunucu çökmeleri:** Özel log filtresi 404 yanıtında `TypeError` fırlatıyordu; Windows kod sayfasıyla (cp1254) gelen UTF-8 dışı istek gövdesi `UnicodeDecodeError` ile sunucuyu düşürüyordu. İkisi düzeltildi ve `TestServerInput` testleri eklendi.
5. **"gitti" kelimesi Git sinyali sayılıyordu:** "tatile gitti" gibi konu dışı cümleler `FALLBACK_01` yerine `NETLESTIR_01`'e düşüyordu; kelime sınırı kontrolü ve `test_gitti_is_not_a_git_signal` eklendi.
