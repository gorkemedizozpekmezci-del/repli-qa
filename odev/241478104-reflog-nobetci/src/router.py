#!/usr/bin/env python3
"""Reflog Nöbetçi — JEV System One hibrit yönlendirici.

Karar merdiveni (SPEC.md §4): guard → kurallar → yerel model → (isteğe bağlı) LLM
→ NETLESTIR / FALLBACK. Her yanıt `contract.validate` ile denetlenir.

Kullanım:
    python src/router.py "git reset --hard attım commitlerim gitti"
    python src/router.py --no-llm "merge conflict çıktı"
"""

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

import guards
import llm_client
import local_model
from contract import content_clips, load_catalog, routable_ids, validate
from textnorm import normalize

# Eşikler catalog.json içindeki örnek sorular (geliştirme seti) üzerinde ayarlandı.
RULE_MIN_SCORE = 4
RULE_MIN_MARGIN = 2
LOCAL_MIN_SIM = 0.20
LOCAL_MIN_MARGIN = 0.03

_llm_pool = ThreadPoolExecutor(max_workers=4)


def _result(clip_id: str, confidence: float, reason: str, layer: str, t0: float) -> dict:
    cat = load_catalog()
    return {
        "clip_id": clip_id,
        "category": cat["by_id"][clip_id]["category"],
        "confidence": round(max(0.0, min(1.0, confidence)), 3),
        "reason": reason,
        "fallback": clip_id in (cat["fallback_clip"], cat["clarify_clip"]),
        "layer": layer,
        "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


def rule_scores(q: str) -> list[tuple[str, int, list[str]]]:
    """(clip_id, skor, eşleşen anahtar kelimeler), büyükten küçüğe."""
    out = []
    for clip in content_clips():
        hits = [kw for kw in clip["keywords"] if normalize(kw) in q]
        score = sum(clip["keywords"][kw] for kw in hits)
        out.append((clip["id"], score, hits))
    return sorted(out, key=lambda x: x[1], reverse=True)


def _ask_llm(query: str, model: str | None, timeout_s: float) -> dict | None:
    """LLM önerisini zaman sınırı içinde alır; geçersiz/geciken yanıt None döner."""
    clips = content_clips()
    future = _llm_pool.submit(llm_client.classify, query, clips, model, timeout_s)
    try:
        data = future.result(timeout=timeout_s)
    except (FutureTimeout, llm_client.LLMError):
        return None
    if data.get("clip_id") not in routable_ids():
        return None  # katalog dışı / uydurma ID kullanıcıya asla ulaşmaz
    try:
        conf = float(data.get("confidence", 0.6))
    except (TypeError, ValueError):
        conf = 0.6
    return {"clip_id": data["clip_id"], "confidence": conf,
            "reason": str(data.get("reason") or "LLM sınıflandırması.")}


def route(query: str | None, *, use_llm: bool | None = None, model: str | None = None,
          timeout_ms: int | None = None) -> dict:
    t0 = time.perf_counter()
    cat = load_catalog()
    q = normalize(query)

    # 1) Guard
    blocked = guards.check(q)
    if blocked:
        return _final(_result(cat["fallback_clip"], 1.0, blocked, "guard", t0), t0)

    # 2) Kural katmanı
    ranked = rule_scores(q)
    (best_id, best, hits), second = ranked[0], ranked[1][1]
    if best >= RULE_MIN_SCORE and best - second >= RULE_MIN_MARGIN:
        conf = 0.6 + 0.05 * best + 0.03 * (best - second)
        reason = "Kural katmanı: " + ", ".join(f"'{h}'" for h in hits) + " eşleşti."
        return _final(_result(best_id, min(conf, 0.99), reason, "rules", t0), t0)

    # 3) Yerel hafif model
    sims = local_model.scores(q)
    (sim_id, sim), sim2 = sims[0], sims[1][1]
    if sim >= LOCAL_MIN_SIM and sim - sim2 >= LOCAL_MIN_MARGIN:
        conf = 0.5 + sim
        reason = f"Yerel model: en yakın klip benzerliği {sim:.2f} (ikinci {sim2:.2f})."
        return _final(_result(sim_id, min(conf, 0.95), reason, "local-model", t0), t0)

    # 4) İsteğe bağlı LLM
    if use_llm is None:
        use_llm = llm_client.available()
    if use_llm:
        t_ms = timeout_ms if timeout_ms is not None else llm_client.timeout_ms()
        remaining = max(0.05, t_ms / 1000 - (time.perf_counter() - t0))
        suggestion = _ask_llm(query or "", model, remaining)
        if suggestion:
            return _final(_result(suggestion["clip_id"], suggestion["confidence"],
                                  "LLM: " + suggestion["reason"], "llm", t0), t0)

    # 5) Son karar: konu içi ama belirsiz mi, yoksa konu dışı mı?
    if guards.has_git_signal(q) or best > 0:
        reason = f"Git ile ilgili ama belirsiz (kural skoru {best}, benzerlik {sim:.2f}); detay istendi."
        return _final(_result(cat["clarify_clip"], 0.5, reason, "fallback", t0), t0)
    reason = f"Git sinyali yok (benzerlik {sim:.2f}); konu dışı, güvenli fallback."
    return _final(_result(cat["fallback_clip"], 0.8, reason, "fallback", t0), t0)


def _final(out: dict, t0: float) -> dict:
    """Savunma hattı: sözleşmeyi bozan bir yanıt kullanıcıya ulaşmaz."""
    errors = validate(out)
    if errors:
        cat = load_catalog()
        return _result(cat["fallback_clip"], 1.0,
                       "Sözleşme ihlali yakalandı: " + "; ".join(errors), "fallback", t0)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Reflog Nöbetçi yönlendiricisi")
    parser.add_argument("query", nargs="*", help="Kullanıcı sorusu")
    parser.add_argument("--no-llm", action="store_true", help="LLM katmanını kapat")
    parser.add_argument("--model", help="OpenRouter model adı")
    args = parser.parse_args()
    text = " ".join(args.query)
    out = route(text, use_llm=False if args.no_llm else None, model=args.model)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
