"""Klip kataloğu ve router JSON sözleşmesi (SPEC.md §3)."""

import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT / "catalog.json"

LAYERS = {"guard", "rules", "local-model", "llm", "fallback"}
REQUIRED_KEYS = {"clip_id", "category", "confidence", "reason", "fallback", "layer", "latency_ms"}


@lru_cache(maxsize=1)
def load_catalog() -> dict:
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    data["by_id"] = {c["id"]: c for c in data["clips"]}
    return data


def system_ids() -> set[str]:
    cat = load_catalog()
    return {cat["fallback_clip"], cat["clarify_clip"]}


def routable_ids() -> set[str]:
    """Router'ın döndürebileceği ID'ler: bekleme döngüsü hariç her şey."""
    cat = load_catalog()
    return set(cat["by_id"]) - {cat["loop_clip"]}


def content_clips() -> list[dict]:
    """Kural ve model katmanlarının seçebileceği içerik klipleri."""
    cat = load_catalog()
    skip = system_ids() | {cat["loop_clip"]}
    return [c for c in cat["clips"] if c["id"] not in skip]


def validate(out: dict) -> list[str]:
    """Sözleşme ihlallerini döndürür; boş liste = geçerli."""
    errors = []
    if not isinstance(out, dict):
        return ["yanıt bir JSON nesnesi değil"]
    missing = REQUIRED_KEYS - out.keys()
    if missing:
        errors.append(f"eksik alanlar: {sorted(missing)}")
        return errors

    by_id = load_catalog()["by_id"]
    clip_id = out["clip_id"]
    if clip_id not in routable_ids():
        errors.append(f"geçersiz clip_id: {clip_id!r}")
    elif out["category"] != by_id[clip_id]["category"]:
        errors.append(f"kategori uyuşmuyor: {out['category']!r} != {by_id[clip_id]['category']!r}")

    conf = out["confidence"]
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0.0 <= conf <= 1.0:
        errors.append(f"confidence [0,1] aralığında değil: {conf!r}")
    if not isinstance(out["reason"], str) or not out["reason"].strip():
        errors.append("reason boş")
    if not isinstance(out["fallback"], bool):
        errors.append("fallback bool değil")
    elif out["fallback"] != (clip_id in system_ids()):
        errors.append("fallback bayrağı clip_id ile tutarsız")
    if out["layer"] not in LAYERS:
        errors.append(f"bilinmeyen layer: {out['layer']!r}")
    lat = out["latency_ms"]
    if isinstance(lat, bool) or not isinstance(lat, (int, float)) or lat < 0:
        errors.append(f"latency_ms geçersiz: {lat!r}")
    return errors
