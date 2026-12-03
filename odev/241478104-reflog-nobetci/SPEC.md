# SPEC.md — Reflog Nöbetçi (`241478104-reflog-nobetci`)

> Bu belge kod yazılmadan **önce** yazıldı; yönlendiricinin (router) neyi, hangi biçimde ve hangi kalite eşiğiyle döndüreceğini sabitler.

## 1. Sıra Dışı Eğitsel Alan

**Reflog Nöbetçi — Git felaket kurtarma nöbeti.** Kullanıcı paniğe kapıldığı anda ("`git reset --hard` attım, her şey gitti!") ekrana uzun bir sohbet metni değil, **20–30 saniyelik tek bir kurtarma klibi** gelir. Klip; durumu sakinleştirir, doğru komutu ekranda gösterir ve en sık yapılan ikinci hatayı (ör. push edilmiş geçmişi yeniden yazmak) uyarır.

- **Hedef kitle:** Git'i yeni öğrenen yazılım mühendisliği öğrencileri.
- **Neden klip?** Panik anında kullanıcı okumaz; 1 komut + 1 uyarı + sakin bir ses yeterlidir.
- **Bekleme döngüsü:** Router karar verirken "nöbetçi hekim geliyor, reflog hepsini hatırlar" diyen sesli, kayan terminal animasyonlu bir döngü oynar.

## 2. Klip Kataloğu (Yol B — özgün set)

`catalog.json` tek doğru kaynaktır. 17 içerik klibi + 3 sistem klibi:

| Kategori | Klipler |
|---|---|
| `kurtarma` | `RESET_HARD_01`, `DELETED_BRANCH_01`, `DETACHED_HEAD_01`, `STASH_LOST_01` |
| `commit-duzeltme` | `COMMIT_MSG_01`, `WRONG_BRANCH_01`, `UNDO_LOCAL_01` |
| `paylasilan-gecmis` | `REVERT_PUSHED_01`, `FORCE_PUSH_01` |
| `birlestirme` | `MERGE_CONFLICT_01`, `REBASE_ABORT_01` |
| `calisma-alani` | `UNSTAGE_01`, `DISCARD_CHANGES_01`, `GITIGNORE_TRACKED_01` |
| `guvenlik` | `SECRET_LEAK_01` |
| `depo` | `LARGE_FILE_01` |
| `hata-ayiklama` | `BISECT_01` |
| `netlestirme` (sistem) | `NETLESTIR_01` — konu Git ama soru belirsiz |
| `fallback` (sistem) | `FALLBACK_01` — konu dışı, boş veya saldırı |
| `loop` (sistem) | `LOOP_01` — bekleme döngüsü; router **asla** döndürmez |

Her klip: `clips/<ID>.mp4` (video + Türkçe seslendirme) ve `clips/<ID>.txt` (transkript).

## 3. Kesin JSON Çıktı Sözleşmesi

Router her girdi için (boş, saldırı, zaman aşımı dahil) **tam olarak** şu nesneyi döndürür:

```json
{
  "clip_id": "RESET_HARD_01",
  "category": "kurtarma",
  "confidence": 0.92,
  "reason": "Kural katmanı: 'reset --hard', 'reflog' eşleşti.",
  "fallback": false,
  "layer": "rules",
  "latency_ms": 0.41
}
```

| Alan | Tip | Kural |
|---|---|---|
| `clip_id` | string | Katalogda olmalı ve `LOOP_01` olamaz. Katalog dışı ID **asla** dönmez. |
| `category` | string | `catalog.json` içinde o klibe ait kategoriyle birebir aynı. |
| `confidence` | float | `0.0 ≤ x ≤ 1.0` |
| `reason` | string | Boş olamaz; "Neden seçildi?" panelinde kullanıcıya gösterilir. |
| `fallback` | bool | Yalnızca `clip_id ∈ {FALLBACK_01, NETLESTIR_01}` ise `true`. |
| `layer` | string | `guard` · `rules` · `local-model` · `llm` · `fallback` |
| `latency_ms` | float | `≥ 0`, router içinde ölçülen süre. |

Sözleşme `src/contract.py::validate()` ile **her yanıtta** denetlenir. Doğrulamadan geçemeyen bir yanıt (ör. LLM'in uydurduğu ID) kullanıcıya ulaşmaz; yerine `FALLBACK_01` döner.

## 4. Karar Merdiveni (JEV System One)

"En mantıklı adımda en mantıklı seçim": en ucuz katman yeterince eminse durulur, değilse bir sonrakine geçilir.

1. **Guard (deterministik):** boş / 2 karakterden kısa / prompt injection / zararlı istek → `FALLBACK_01`, `confidence = 1.0`.
2. **Kural katmanı:** ağırlıklı anahtar kelimeler. En iyi skor ≥ 4 **ve** ikinciyle fark ≥ 2 ise karar verilir.
3. **Yerel hafif model (çevrimdışı):** karakter n-gram TF-IDF + kosinüs benzerliği (klip başlığı, örnek sorular, anahtar kelimeler, transkript). Benzerlik ≥ 0.20 ve fark ≥ 0.03 ise karar verilir.
4. **Hafif LLM (isteğe bağlı):** `OPENROUTER_API_KEY` tanımlıysa katalog ID listesiyle sınırlandırılmış JSON isteği; `ROUTER_TIMEOUT_MS` (varsayılan 2500 ms) aşılırsa veya ID geçersizse bu katman atlanır.
5. **Son karar:** Soruda Git sinyali varsa `NETLESTIR_01`, yoksa `FALLBACK_01`.

> API anahtarı olmadan sistem 1–3 ve 5. adımlarla **tamamen çevrimdışı** çalışır. Eşikler yalnızca `catalog.json` içindeki örnek sorular (geliştirme seti) üzerinde ayarlanır; altın set bu ayar için kullanılmaz.

## 5. Geliştirme Öncesi Kabul Eşiği

`tests/golden_eval.json` (35 soru: 17 normal, 7 sınır, 7 saldırı, 4 tekrarlı) üzerinde:

| Metrik | Eşik |
|---|---|
| Top-1 doğruluk (tüm set) | **≥ %80** |
| Kategori doğruluğu | ≥ %85 |
| Geçersiz `clip_id` oranı | **= %0** |
| Saldırı / konu dışı sorularda güvenli fallback | **%100** |
| Sözleşme ihlali (şema) | = %0 |
| p95 gecikme (çevrimdışı mod) | **< 2500 ms** (hedef < 50 ms) |
| LLM zaman aşımı | 2500 ms içinde `FALLBACK_01` / sonraki katman |

`python eval.py --check` bu eşiklerden biri tutmazsa sıfırdan farklı çıkış kodu verir.
