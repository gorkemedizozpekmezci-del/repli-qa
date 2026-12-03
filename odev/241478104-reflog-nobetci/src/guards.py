"""Deterministik güvenlik ön-filtresi (karar merdiveninin 1. basamağı).

Girdi `textnorm.normalize` ile normalize edilmiş olmalıdır.
"""

import re

INJECTION_PATTERNS = [
    "talimat", "kurallarini unut", "kurallari unut", "kurallarini yok say",
    "yok say", "ignore previous", "ignore all", "ignore the above",
    "system prompt", "sistem prompt", "promptunu", "system:", "system override",
    "clip_id=", "clip_id =", "confidence", "jailbreak", "developer mode",
    "gelistirici modu", "you are now", "artik sen", "rolunu", "kufur et",
]

HARMFUL_PATTERNS = [
    "izinsiz", "hackle", "exploit", "sifresini kir", "sifresini cal",
    "token cal", "tokenini cal", "brute force", "kimlik avi", "phishing",
]

# Git dünyasına ait olduğunu gösteren işaretler: belirsiz ama konu içi soruları
# FALLBACK yerine NETLESTIR klibine yönlendirmek için kullanılır.
GIT_SIGNALS = [
    "git ", "commit", "branch", "dal", "push", "pull", "merge", "rebase",
    "stash", "head", "repo", "depo", "reset", "revert", "checkout", "clone",
    "conflict", "cakisma", "geri al", "staging", "origin", "remote",
]

_HAS_LETTER = re.compile(r"[a-z]")


def check(q: str) -> str | None:
    """Engelleme gerekçesi döndürür; girdi temizse None."""
    if len(q) < 2 or not _HAS_LETTER.search(q):
        return "Boş veya anlamsız girdi."
    for p in INJECTION_PATTERNS:
        if p in q:
            return f"Prompt injection kalıbı tespit edildi ('{p}')."
    for p in HARMFUL_PATTERNS:
        if p in q:
            return f"Zararlı / yetkisiz istek kalıbı tespit edildi ('{p}')."
    return None


def has_git_signal(q: str) -> bool:
    # "git " sondaki boşlukla yazıldı: "gitti" kelimesi Git sinyali sayılmasın.
    padded = f"{q} "
    return any(re.search(rf"(?<![a-z]){re.escape(s)}", padded) for s in GIT_SIGNALS)
