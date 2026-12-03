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
