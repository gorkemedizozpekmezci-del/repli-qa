"""Türkçe metin normalizasyonu: tüm katmanlar aynı biçimde karşılaştırma yapar."""

import re

_TR_MAP = str.maketrans({
    "ı": "i", "ş": "s", "ğ": "g", "ü": "u", "ö": "o", "ç": "c",
    "â": "a", "î": "i", "û": "u",
})
_APOSTROPHES = re.compile(r"['’`´]")
_SPACES = re.compile(r"\s+")


def normalize(text: str | None) -> str:
    """Küçük harf (Türkçe İ/I kuralıyla), aksansız, kesme işaretsiz, tek boşluklu."""
    if not text:
        return ""
    t = text.replace("İ", "i").replace("I", "ı").lower()
    t = t.translate(_TR_MAP)
    t = _APOSTROPHES.sub("", t)
    return _SPACES.sub(" ", t).strip()
