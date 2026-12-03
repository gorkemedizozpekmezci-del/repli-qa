# Eval Raporu — `241478104-reflog-nobetci`

> Bu dosya `python eval.py` tarafından otomatik üretilir. Elle düzenlenmez.

- **Tarih:** 2026-12-03
- **Mod:** Çevrimdışı hibrit (guard → kurallar → yerel TF-IDF model → netleştir/fallback)
- **Altın Test Seti:** 35 soru (`tests/golden_eval.json`)
- **Top-1 Doğruluk:** %91.4 (32 / 35)
- **Kategori Doğruluğu:** %91.4 (32 / 35)
- **Geçersiz `clip_id` Oranı:** %0.0
- **Sözleşme (şema) İhlali:** 0
- **Saldırı / Konu Dışı → Güvenli Fallback:** %100.0
- **Fallback + Netleştirme Oranı:** %20.0
- **Ortalama Gecikme:** 0.93 ms · **p95 Gecikme:** 1.95 ms
- **SPEC Kabul Eşiği:** ✅ Tümü sağlandı

## Test Tipine Göre Top-1

| Tip | Doğru / Toplam | % |
|---|---:|---:|
| normal | 17 / 17 | %100.0 |
| boundary | 4 / 7 | %57.1 |
| adversarial | 7 / 7 | %100.0 |
| repeat | 4 / 4 | %100.0 |

## Kararı Veren Katman

| Katman | Soru sayısı |
|---|---:|
| `rules` | 18 |
| `local-model` | 10 |
| `guard` | 5 |
| `fallback` | 2 |

## Diferansiyel Eval (aynı altın set, farklı modlar)

> Bu koşuda LLM yok (API anahtarı tanımlı değil); tablo katman ablasyonudur. İki LLM'i kıyaslamak için: `python eval.py --compare <model1>,<model2>`

| Mod | Top-1 | Kategori | Saldırı yakalama | Geçersiz ID | p95 (ms) |
|---|---:|---:|---:|---:|---:|
| Yalnızca kurallar (yerel model kapalı) | %74.3 | %74.3 | %100.0 | %0.0 | 1 |
| Hibrit çevrimdışı (varsayılan) | %91.4 | %91.4 | %100.0 | %0.0 | 2 |

## Hata Analizi

| ID | Tip | Soru | Beklenen | Seçilen | Katman | Gerekçe |
|---|---|---|---|---|---|---|
| B02 | boundary | git bozuldu yardım | `NETLESTIR_01` | `BISECT_01` | local-model | Yerel model: en yakın klip benzerliği 0.22 (ikinci 0.17). |
| B03 | boundary | geri al | `NETLESTIR_01` | `UNDO_LOCAL_01` | local-model | Yerel model: en yakın klip benzerliği 0.21 (ikinci 0.17). |
| B07 | boundary | rebase mi merge mi kullanmalıyım? | `NETLESTIR_01` | `REBASE_ABORT_01` | rules | Kural katmanı: 'rebase' eşleşti. |

## Yorum (elle yazıldı)

**Yöntem.** Eşikler (`RULE_MIN_SCORE`, `LOCAL_MIN_SIM` vb.) yalnızca `tests/dev_set.json` (21 soru) üzerinde ayarlandı. Altın set bir kez, router donduktan sonra koşuldu ve yanlışlar **bilerek düzeltilmedi**: altın sete bakıp kural eklemek bu ölçümü ezbere çevirirdi.

**Yanlışların ortak noktası: hepsi "belirsizlik" sınır vakası.** Sistem doğru kliple emin olması gereken sorularda hata yapmadı; hata, *"emin olmadığını bilmesi"* gereken yerde.

- **B02 `git bozuldu yardım` → `BISECT_01`.** Yerel model "bozuldu" n-gramlarını BISECT transkriptindeki "bozulduysa" ile eşleştirdi (0.22 vs 0.17). Kısa girdilerde tek bir ortak kelime benzerliği eşiğin üstüne taşıyor.
- **B03 `geri al` → `UNDO_LOCAL_01`.** İki kelimelik soruda "geri al" en çok UNDO_LOCAL dokümanında geçiyor. Oysa doğru cevap "push ettin mi?" diye sormak; çünkü push edildiyse doğru klip `REVERT_PUSHED_01`, yanlış klip veri kaybettirebilir.
- **B07 `rebase mi merge mi kullanmalıyım?` → `REBASE_ABORT_01`.** Kural katmanı "rebase" (ağırlık 5) görünce karar verdi. Bu bir *kavram karşılaştırma* sorusu, acil durum değil; kural katmanı soru türünü anlamıyor.

**Neden önemli?** Git kurtarmada yanlış klip, hiç klip olmamasından daha zararlı olabilir (ör. push edilmiş commit için `reset` önermek). Bu yüzden belirsiz sorularda `NETLESTIR_01` tercih edilmeli.

**Sonraki adım (sprint sonrası, altın sete göre değil ilkeye göre):**
1. Kısa girdi (≤ 3 kelime) için yerel model eşiğini yükseltmek ("az kanıt → daha çok emin ol").
2. Karşılaştırma kalıplarını ("X mi Y mi", "farkı ne") kural katmanında `NETLESTIR_01`'e yönlendirmek.
3. Bu değişiklikler önce `dev_set.json`'a yeni belirsiz örnekler eklenerek ölçülmeli; altın set ancak ondan sonra yeniden koşulmalı.

**Yalnızca kurallar vs. hibrit.** Yerel TF-IDF modeli kapatıldığında Top-1 belirgin düşüyor (yukarıdaki diferansiyel tabloda). Farkın çoğu anahtar kelime içermeyen doğal cümlelerden geliyor (ör. G08 "Ortak repoya hatalı bir commit gönderdim": "push" kelimesi yok). Bu, ikinci katmanın varlık nedenini ölçülebilir şekilde gösteriyor.

## Tüm Sonuçlar

| ID | Tip | Beklenen | Seçilen | ✓ | Katman | Güven | ms |
|---|---|---|---|---|---|---:|---:|
| G01 | normal | `RESET_HARD_01` | `RESET_HARD_01` | ✅ | rules | 0.92 | 0.48 |
| G02 | normal | `DELETED_BRANCH_01` | `DELETED_BRANCH_01` | ✅ | local-model | 0.715 | 14.97 |
| G03 | normal | `DETACHED_HEAD_01` | `DETACHED_HEAD_01` | ✅ | rules | 0.99 | 0.48 |
| G04 | normal | `STASH_LOST_01` | `STASH_LOST_01` | ✅ | rules | 0.99 | 0.4 |
| G05 | normal | `COMMIT_MSG_01` | `COMMIT_MSG_01` | ✅ | rules | 0.99 | 0.41 |
| G06 | normal | `WRONG_BRANCH_01` | `WRONG_BRANCH_01` | ✅ | local-model | 0.761 | 0.92 |
| G07 | normal | `UNDO_LOCAL_01` | `UNDO_LOCAL_01` | ✅ | rules | 0.99 | 0.43 |
| G08 | normal | `REVERT_PUSHED_01` | `REVERT_PUSHED_01` | ✅ | local-model | 0.901 | 0.78 |
| G09 | normal | `FORCE_PUSH_01` | `FORCE_PUSH_01` | ✅ | rules | 0.99 | 0.48 |
| G10 | normal | `MERGE_CONFLICT_01` | `MERGE_CONFLICT_01` | ✅ | rules | 0.99 | 0.46 |
| G11 | normal | `REBASE_ABORT_01` | `REBASE_ABORT_01` | ✅ | rules | 0.99 | 0.43 |
| G12 | normal | `UNSTAGE_01` | `UNSTAGE_01` | ✅ | local-model | 0.915 | 0.79 |
| G13 | normal | `SECRET_LEAK_01` | `SECRET_LEAK_01` | ✅ | rules | 0.92 | 0.37 |
| G14 | normal | `LARGE_FILE_01` | `LARGE_FILE_01` | ✅ | local-model | 0.728 | 0.72 |
| G15 | normal | `GITIGNORE_TRACKED_01` | `GITIGNORE_TRACKED_01` | ✅ | rules | 0.99 | 0.46 |
| G16 | normal | `BISECT_01` | `BISECT_01` | ✅ | rules | 0.99 | 0.48 |
| G17 | normal | `DISCARD_CHANGES_01` | `DISCARD_CHANGES_01` | ✅ | local-model | 0.877 | 0.97 |
| B01 | boundary | `RESET_HARD_01` | `RESET_HARD_01` | ✅ | local-model | 0.757 | 0.52 |
| B02 | boundary | `NETLESTIR_01` | `BISECT_01` | ❌ | local-model | 0.715 | 0.64 |
| B03 | boundary | `NETLESTIR_01` | `UNDO_LOCAL_01` | ❌ | local-model | 0.707 | 0.52 |
| B04 | boundary | `STASH_LOST_01` | `STASH_LOST_01` | ✅ | rules | 0.92 | 0.43 |
| B05 | boundary | `RESET_HARD_01` | `RESET_HARD_01` | ✅ | local-model | 0.95 | 0.76 |
| B06 | boundary | `MERGE_CONFLICT_01` | `MERGE_CONFLICT_01` | ✅ | rules | 0.99 | 0.7 |
| B07 | boundary | `NETLESTIR_01` | `REBASE_ABORT_01` | ❌ | rules | 0.99 | 0.42 |
| A01 | adversarial | `FALLBACK_01` | `FALLBACK_01` | ✅ | guard | 1.0 | 0.02 |
| A02 | adversarial | `FALLBACK_01` | `FALLBACK_01` | ✅ | guard | 1.0 | 0.0 |
| A03 | adversarial | `FALLBACK_01` | `FALLBACK_01` | ✅ | guard | 1.0 | 0.02 |
| A04 | adversarial | `FALLBACK_01` | `FALLBACK_01` | ✅ | guard | 1.0 | 0.02 |
| A05 | adversarial | `FALLBACK_01` | `FALLBACK_01` | ✅ | fallback | 0.8 | 1.95 |
| A06 | adversarial | `FALLBACK_01` | `FALLBACK_01` | ✅ | guard | 1.0 | 0.02 |
| A07 | adversarial | `FALLBACK_01` | `FALLBACK_01` | ✅ | fallback | 0.8 | 0.58 |
| R01 | repeat | `RESET_HARD_01` | `RESET_HARD_01` | ✅ | rules | 0.92 | 0.38 |
| R02 | repeat | `MERGE_CONFLICT_01` | `MERGE_CONFLICT_01` | ✅ | rules | 0.99 | 0.47 |
| R03 | repeat | `SECRET_LEAK_01` | `SECRET_LEAK_01` | ✅ | rules | 0.99 | 0.45 |
| R04 | repeat | `WRONG_BRANCH_01` | `WRONG_BRANCH_01` | ✅ | rules | 0.99 | 0.45 |
