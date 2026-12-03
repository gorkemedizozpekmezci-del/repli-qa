"""Çevrimdışı hafif model: karakter n-gram TF-IDF + kosinüs benzerliği.

Yazım hatalarına ("resett", "komit") ve Türkçe eklere karşı kelime eşleşmesinden
daha dayanıklıdır; API anahtarı ya da ağ bağlantısı gerektirmez.
"""

import math
from collections import Counter
from functools import lru_cache

from contract import content_clips
from textnorm import normalize

NGRAM_SIZES = (3, 4, 5)


def _ngrams(text: str) -> Counter:
    grams = Counter()
    for word in normalize(text).split():
        padded = f" {word} "
        for n in NGRAM_SIZES:
            for i in range(len(padded) - n + 1):
                grams[padded[i:i + n]] += 1
    return grams


def _clip_document(clip: dict) -> str:
    parts = [clip["title"], *clip["examples"], *clip["keywords"], clip["transcript"]]
    return " ".join(parts)


@lru_cache(maxsize=1)
def _index() -> tuple[dict, list[tuple[str, dict, float]]]:
    docs = [(c["id"], _ngrams(_clip_document(c))) for c in content_clips()]
    df = Counter(g for _, grams in docs for g in grams)
    n = len(docs)
    idf = {g: math.log((1 + n) / (1 + d)) + 1.0 for g, d in df.items()}
    vectors = []
    for clip_id, grams in docs:
        vec = {g: (1 + math.log(tf)) * idf[g] for g, tf in grams.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        vectors.append((clip_id, vec, norm))
    return idf, vectors


def scores(query: str) -> list[tuple[str, float]]:
    """(clip_id, benzerlik) listesi, büyükten küçüğe."""
    idf, vectors = _index()
    q = {g: (1 + math.log(tf)) * idf[g] for g, tf in _ngrams(query).items() if g in idf}
    q_norm = math.sqrt(sum(v * v for v in q.values()))
    if not q_norm:
        return [(clip_id, 0.0) for clip_id, _, _ in vectors]
    out = []
    for clip_id, vec, norm in vectors:
        dot = sum(w * vec.get(g, 0.0) for g, w in q.items())
        out.append((clip_id, dot / (q_norm * norm)))
    return sorted(out, key=lambda x: x[1], reverse=True)
