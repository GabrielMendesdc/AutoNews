"""Filtro de relevância — palavras-chave e pesos vêm do tema ativo (topics/<tema>.py)."""
import re
from functools import lru_cache

from topics import TOPIC as T


@lru_cache(maxsize=None)
def _pattern(kw: str) -> re.Pattern:
    """Palavras curtas (<= 3 letras: 'ai', 'idf', 'war') só batem inteiras;
    as maiores também como prefixo ('iran' → 'iranian', 'agent' → 'agents')."""
    tail = r"(?![a-z0-9])" if len(kw) <= 3 else ""
    return re.compile(r"(?<![a-z0-9])" + re.escape(kw) + tail)


def has_kw(kw: str, text: str) -> bool:
    """`text` já deve estar em minúsculas."""
    return _pattern(kw).search(text) is not None


def score(article: dict) -> int:
    """Retorna -1 (blacklist), 0 (sem keyword obrigatória) ou N (score)."""
    text = " ".join([
        article.get("title", "") or "",
        article.get("description", "") or "",
        article.get("content", "") or "",
    ]).lower()

    if any(has_kw(bad, text) for bad in T.BLACKLIST_KEYWORDS):
        return -1

    if not any(has_kw(kw, text) for kw in T.REQUIRED_KEYWORDS):
        return 0

    return sum(pts for kw, pts in T.RELEVANCE_KEYWORDS.items() if has_kw(kw, text))


def filter_relevant(articles: list[dict]) -> list[dict]:
    kept, n_black, n_low = [], 0, 0
    for art in articles:
        s = score(art)
        if s == -1:
            n_black += 1
        elif s < T.RELEVANCE_MIN_SCORE:
            n_low += 1
        else:
            art["_relevance_score"] = s
            kept.append(art)

    kept.sort(key=lambda a: a.get("_relevance_score", 0), reverse=True)
    print(f"  🔎 Relevância: {len(kept)} aprovados | {n_black} blacklist | {n_low} score baixo")
    return kept
