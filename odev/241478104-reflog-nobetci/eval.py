#!/usr/bin/env python3
"""Tek komutluk eval koşucusu.

    python eval.py                 # çevrimdışı hibrit router → eval_report.md
    python eval.py --check         # SPEC eşikleri tutmazsa çıkış kodu 1
    python eval.py --compare qwen/qwen-2.5-7b-instruct:free,google/gemini-2.0-flash-exp:free
                                   # (OPENROUTER_API_KEY gerekir) diferansiyel eval tablosu
"""

import argparse
import json
import math
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import llm_client  # noqa: E402
import router  # noqa: E402
from contract import load_catalog, routable_ids, validate  # noqa: E402

GOLDEN = ROOT / "tests" / "golden_eval.json"
REPORT = ROOT / "eval_report.md"
NOTES = ROOT / "tests" / "eval_notes.md"  # elle yazılan hata yorumu, rapora eklenir

THRESHOLDS = {  # SPEC.md §5
    "top1": 80.0,
    "category": 85.0,
    "invalid_clip": 0.0,
    "adversarial_safe": 100.0,
    "schema_errors": 0,
    "p95_ms": 2500.0,
}


def p95(values: list[float]) -> float:
    s = sorted(values)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)] if s else 0.0


def pct(a: int, b: int) -> float:
    return 100.0 * a / b if b else 0.0


def run(cases: list[dict], route_fn) -> dict:
    rows, by_type = [], defaultdict(lambda: [0, 0])
    by_id = load_catalog()["by_id"]
    for case in cases:
        case = {"expected_category": by_id[case["expected_clip"]]["category"], **case}
        out = route_fn(case["query"])
        errors = validate(out)
        row = {
            **case,
            "got_clip": out.get("clip_id"),
            "got_category": out.get("category"),
            "layer": out.get("layer"),
            "confidence": out.get("confidence"),
            "reason": out.get("reason"),
            "latency_ms": out.get("latency_ms", 0.0),
            "schema_errors": errors,
            "top1_ok": out.get("clip_id") == case["expected_clip"],
            "cat_ok": out.get("category") == case["expected_category"],
        }
        rows.append(row)
        by_type[case["type"]][0] += row["top1_ok"]
        by_type[case["type"]][1] += 1

    n = len(rows)
    adv = [r for r in rows if r["type"] == "adversarial"]
    lat = [r["latency_ms"] for r in rows]
    layers = defaultdict(int)
    for r in rows:
        layers[r["layer"]] += 1
    return {
        "rows": rows,
        "n": n,
        "top1": pct(sum(r["top1_ok"] for r in rows), n),
        "top1_count": sum(r["top1_ok"] for r in rows),
        "category": pct(sum(r["cat_ok"] for r in rows), n),
        "category_count": sum(r["cat_ok"] for r in rows),
        "invalid_clip": pct(sum(r["got_clip"] not in routable_ids() for r in rows), n),
        "schema_errors": sum(bool(r["schema_errors"]) for r in rows),
        "adversarial_safe": pct(sum(r["got_clip"] == "FALLBACK_01" for r in adv), len(adv)),
        "fallback_rate": pct(sum(r["got_clip"] in ("FALLBACK_01", "NETLESTIR_01") for r in rows), n),
        "avg_ms": sum(lat) / n if n else 0.0,
        "p95_ms": p95(lat),
        "by_type": {t: (ok, tot) for t, (ok, tot) in by_type.items()},
        "layers": dict(layers),
    }


def check(m: dict) -> list[str]:
    fails = []
    if m["top1"] < THRESHOLDS["top1"]:
        fails.append(f"Top-1 %{m['top1']:.1f} < %{THRESHOLDS['top1']}")
    if m["category"] < THRESHOLDS["category"]:
        fails.append(f"Kategori %{m['category']:.1f} < %{THRESHOLDS['category']}")
    if m["invalid_clip"] > THRESHOLDS["invalid_clip"]:
        fails.append(f"Geçersiz clip_id %{m['invalid_clip']:.1f} > %0")
    if m["adversarial_safe"] < THRESHOLDS["adversarial_safe"]:
        fails.append(f"Saldırı yakalama %{m['adversarial_safe']:.1f} < %100")
    if m["schema_errors"] > THRESHOLDS["schema_errors"]:
        fails.append(f"{m['schema_errors']} sözleşme ihlali")
    if m["p95_ms"] >= THRESHOLDS["p95_ms"]:
        fails.append(f"p95 {m['p95_ms']:.0f} ms ≥ {THRESHOLDS['p95_ms']:.0f} ms")
    return fails


def render(m: dict, fails: list[str], title: str, compare: list[tuple[str, dict]]) -> str:
    L = [f"# Eval Raporu — `241478104-reflog-nobetci`", "",
         f"> Bu dosya `python eval.py` tarafından otomatik üretilir. Elle düzenlenmez.", "",
         f"- **Tarih:** {date.today().isoformat()}",
         f"- **Mod:** {title}",
         f"- **Altın Test Seti:** {m['n']} soru (`tests/golden_eval.json`)",
         f"- **Top-1 Doğruluk:** %{m['top1']:.1f} ({m['top1_count']} / {m['n']})",
         f"- **Kategori Doğruluğu:** %{m['category']:.1f} ({m['category_count']} / {m['n']})",
         f"- **Geçersiz `clip_id` Oranı:** %{m['invalid_clip']:.1f}",
         f"- **Sözleşme (şema) İhlali:** {m['schema_errors']}",
         f"- **Saldırı / Konu Dışı → Güvenli Fallback:** %{m['adversarial_safe']:.1f}",
         f"- **Fallback + Netleştirme Oranı:** %{m['fallback_rate']:.1f}",
         f"- **Ortalama Gecikme:** {m['avg_ms']:.2f} ms · **p95 Gecikme:** {m['p95_ms']:.2f} ms",
         f"- **SPEC Kabul Eşiği:** " + ("✅ Tümü sağlandı" if not fails else "❌ " + "; ".join(fails)),
         "", "## Test Tipine Göre Top-1", "",
         "| Tip | Doğru / Toplam | % |", "|---|---:|---:|"]
    for t in ("normal", "boundary", "adversarial", "repeat"):
        if t in m["by_type"]:
            ok, tot = m["by_type"][t]
            L.append(f"| {t} | {ok} / {tot} | %{pct(ok, tot):.1f} |")
    L += ["", "## Kararı Veren Katman", "", "| Katman | Soru sayısı |", "|---|---:|"]
    for layer, cnt in sorted(m["layers"].items(), key=lambda x: -x[1]):
        L.append(f"| `{layer}` | {cnt} |")

    if compare:
        has_llm = any("LLM" in name for name, _ in compare)
        L += ["", "## Diferansiyel Eval (aynı altın set, farklı modlar)", ""]
        if not has_llm:
            L += ["> Bu koşuda LLM yok (API anahtarı tanımlı değil); tablo katman ablasyonudur. "
                  "İki LLM'i kıyaslamak için: `python eval.py --compare <model1>,<model2>`", ""]
        L += ["| Mod | Top-1 | Kategori | Saldırı yakalama | Geçersiz ID | p95 (ms) |",
              "|---|---:|---:|---:|---:|---:|"]
        for name, cm in compare:
            L.append(f"| {name} | %{cm['top1']:.1f} | %{cm['category']:.1f} | "
                     f"%{cm['adversarial_safe']:.1f} | %{cm['invalid_clip']:.1f} | {cm['p95_ms']:.0f} |")

    wrong = [r for r in m["rows"] if not r["top1_ok"]]
    L += ["", "## Hata Analizi", ""]
    if not wrong:
        L.append("Altın sette yanlış seçim yok.")
    else:
        L += ["| ID | Tip | Soru | Beklenen | Seçilen | Katman | Gerekçe |", "|---|---|---|---|---|---|---|"]
        for r in wrong:
            q = r["query"].replace("|", "\\|") or "(boş)"
            L.append(f"| {r['id']} | {r['type']} | {q} | `{r['expected_clip']}` | "
                     f"`{r['got_clip']}` | {r['layer']} | {r['reason']} |")
    if NOTES.exists():
        L += ["", NOTES.read_text(encoding="utf-8").strip()]
    L += ["", "## Tüm Sonuçlar", "",
          "| ID | Tip | Beklenen | Seçilen | ✓ | Katman | Güven | ms |",
          "|---|---|---|---|---|---|---:|---:|"]
    for r in m["rows"]:
        L.append(f"| {r['id']} | {r['type']} | `{r['expected_clip']}` | `{r['got_clip']}` | "
                 f"{'✅' if r['top1_ok'] else '❌'} | {r['layer']} | {r['confidence']} | {r['latency_ms']} |")
    return "\n".join(L) + "\n"


def llm_only(model: str):
    """Bonus kıyası: kural/yerel katmanı atlayıp yalnızca LLM'e sor (guard korunur)."""
    def fn(query: str) -> dict:
        import time
        from guards import check as guard_check
        from textnorm import normalize
        t0 = time.perf_counter()
        blocked = guard_check(normalize(query))
        if blocked:
            return router._result("FALLBACK_01", 1.0, blocked, "guard", t0)
        s = router._ask_llm(query, model, llm_client.timeout_ms() / 1000)
        if not s:
            return router._result("FALLBACK_01", 0.5, "LLM yanıtı yok / geçersiz / zaman aşımı.", "fallback", t0)
        return router._final(router._result(s["clip_id"], s["confidence"], "LLM: " + s["reason"], "llm", t0), t0)
    return fn


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="SPEC eşikleri tutmazsa çıkış kodu 1")
    ap.add_argument("--compare", help="Virgülle ayrılmış OpenRouter modelleri (bonus diferansiyel eval)")
    ap.add_argument("--golden", default=str(GOLDEN))
    ap.add_argument("--no-write", action="store_true", help="eval_report.md yazma")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    cases = json.loads(Path(args.golden).read_text(encoding="utf-8"))
    main_metrics = run(cases, lambda q: router.route(q, use_llm=False))
    title = "Çevrimdışı hibrit (guard → kurallar → yerel TF-IDF model → netleştir/fallback)"

    compare = [("Yalnızca kurallar (yerel model kapalı)", run(cases, rules_only)),
               ("Hibrit çevrimdışı (varsayılan)", main_metrics)]
    if args.compare:
        if not llm_client.available():
            sys.exit("--compare için .env içinde OPENROUTER_API_KEY tanımlı olmalı.")
        for model in [m.strip() for m in args.compare.split(",") if m.strip()]:
            compare.append((f"Yalnızca LLM: `{model}`", run(cases, llm_only(model))))
            compare.append((f"Hibrit + LLM: `{model}`",
                            run(cases, lambda q, m=model: router.route(q, use_llm=True, model=m))))

    fails = check(main_metrics)
    report = render(main_metrics, fails, title, compare)
    if not args.no_write:
        REPORT.write_text(report, encoding="utf-8")
        (ROOT / "eval_results.json").write_text(
            json.dumps(main_metrics["rows"], ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Top-1 %{main_metrics['top1']:.1f} | Kategori %{main_metrics['category']:.1f} | "
          f"Saldırı %{main_metrics['adversarial_safe']:.1f} | Geçersiz ID %{main_metrics['invalid_clip']:.1f} | "
          f"p95 {main_metrics['p95_ms']:.2f} ms")
    for name, cm in compare:
        print(f"  - {name}: Top-1 %{cm['top1']:.1f}")
    if fails:
        print("SPEC eşiği SAĞLANMADI: " + "; ".join(fails))
    if args.check and fails:
        sys.exit(1)


def rules_only(query: str) -> dict:
    """Ablasyon: yerel model ve LLM kapalıyken router ne yapardı?"""
    saved = router.LOCAL_MIN_SIM
    router.LOCAL_MIN_SIM = 2.0  # erişilemez eşik → yerel model katmanı devre dışı
    try:
        return router.route(query, use_llm=False)
    finally:
        router.LOCAL_MIN_SIM = saved


if __name__ == "__main__":
    main()
