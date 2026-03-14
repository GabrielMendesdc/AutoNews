"""Filtro de relevância para artigos do conflito Irã/EUA/Israel."""

REQUIRED_KEYWORDS = [
    "iran", "irgc", "tehran", "khamenei", "persian",
    "hezbollah", "hamas", "houthi",
]

RELEVANCE_KEYWORDS = {
    "iran": 3, "irgc": 3, "khamenei": 3, "tehran": 2,
    "israel": 2, "idf": 2, "netanyahu": 2, "mossad": 2,
    "centcom": 2, "pentagon": 2, "trump": 1,
    "missile": 3, "drone": 3, "strike": 3, "attack": 2,
    "airstrike": 3, "ballistic": 3, "shahed": 3, "patriot": 2,
    "thaad": 2, "arrow": 2, "intercept": 2, "launch": 2,
    "bomb": 2, "explosion": 2, "warship": 2,
    "war": 2, "conflict": 2, "military": 2, "nuclear": 2,
    "hezbollah": 2, "hamas": 2, "houthi": 2,
    "casualties": 2, "killed": 2, "dead": 2, "wounded": 2,
    "gulf": 1, "middle east": 2, "strait of hormuz": 3,
    "al udeid": 3, "5th fleet": 3, "bahrain": 1,
    "sanctions": 1, "regime change": 3, "desalination": 3,
    "bapco": 3, "refinery": 2, "oil facility": 2, "pipeline": 2,
}

BLACKLIST_KEYWORDS = [
    "olympic", "olympics", "world cup", "soccer", "football team",
    "wrestling", "chess", "film festival", "cinema", "music award",
    "fashion", "economy growth", "gdp", "stock market", "trade deal",
    "earthquake", "flood", "weather", "climate", "covid", "pandemic",
    "election campaign", "iran nuclear deal 2015",
    "persian new year celebration",
]

RELEVANCE_MIN_SCORE = 4


def score(article: dict) -> int:
    """Retorna -1 (blacklist), 0 (sem keyword obrigatória) ou N (score)."""
    text = " ".join([
        article.get("title", ""),
        article.get("description", ""),
        article.get("content", ""),
    ]).lower()

    for bad in BLACKLIST_KEYWORDS:
        if bad in text:
            return -1

    if not any(kw in text for kw in REQUIRED_KEYWORDS):
        return 0

    return sum(pts for kw, pts in RELEVANCE_KEYWORDS.items() if kw in text)


def filter_relevant(articles: list[dict]) -> list[dict]:
    kept, n_black, n_low = [], 0, 0
    for art in articles:
        s = score(art)
        if s == -1:
            n_black += 1
        elif s < RELEVANCE_MIN_SCORE:
            n_low += 1
        else:
            art["_relevance_score"] = s
            kept.append(art)

    kept.sort(key=lambda a: a.get("_relevance_score", 0), reverse=True)
    print(f"  🔎 Relevância: {len(kept)} aprovados | {n_black} blacklist | {n_low} score baixo")
    return kept
