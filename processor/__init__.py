"""
Seleciona automaticamente o melhor processador disponível:
1. Ollama local (sem rate limit, sem custo) — preferido
2. Gemini Flash (online, free tier) — fallback
3. Resumo local simples — fallback final sem IA
"""
from .ollama_processor import is_available as ollama_ok, process as ollama_process
from .gemini_processor  import is_available as gemini_ok, process as gemini_process
from .relevance import filter_relevant


CATEGORY_KEYWORDS = {
    "timeline":   ["attack", "strike", "launch", "killed", "war", "offensive", "operation"],
    "custos":     ["cost", "billion", "million", "price", "budget", "expense", "interceptor"],
    "aliados":    ["ally", "allies", "nato", "support", "saudi", "gulf", "russia", "china"],
    "alvos":      ["target", "hit", "destroyed", "facility", "base", "nuclear", "refinery", "port"],
    "vitimas":    ["casualties", "killed", "dead", "wounded", "civilian", "deaths", "victims"],
    "estrategia": ["strategy", "doctrine", "tactic", "asymmetric", "deterrence", "plan"],
    "incursoes":  ["ground", "troops", "incursion", "advance", "division", "infantry", "idf"],
}

def classify_articles(articles: list[dict]) -> dict[str, list[dict]]:
    """Classifica artigos sem categoria por keywords no título + descrição."""
    by_cat = {c: [] for c in CATEGORY_KEYWORDS}
    by_cat["timeline"] = []  # fallback — todo artigo vai pra timeline se não bater em nada

    for art in articles:
        text = (art.get("title", "") + " " + art.get("description", "")).lower()
        matched = None
        best = 0
        for cat, kws in CATEGORY_KEYWORDS.items():
            score = sum(1 for kw in kws if kw in text)
            if score > best:
                best = score
                matched = cat
        cat = matched or "timeline"
        art["category"] = cat
        by_cat[cat].append(art)

    for cat, arts in by_cat.items():
        if arts:
            print(f"    {cat:12} → {len(arts)} artigos")

    return {k: v for k, v in by_cat.items() if v}


def _fallback_process(articles_by_category: dict) -> dict:
    """Fallback sem IA — agrupa títulos sem tradução."""
    from utils.date_utils import format_date_pt, MONTH_PT

    summaries = {}
    for category, articles in articles_by_category.items():
        sorted_arts = sorted(articles, key=lambda a: a.get("published_at", ""), reverse=True)
        events = []
        for a in sorted_arts[:3]:
            if not a.get("title"):
                continue
            tags = []
            t = a.get("title", "").lower()
            if any(w in t for w in ["iran", "irgc", "tehran"]): tags.append("Irã")
            if any(w in t for w in ["israel", "idf"]):           tags.append("Israel")
            if any(w in t for w in ["us ", "usa", "trump"]):     tags.append("EUA")
            events.append({
                "date":    format_date_pt(a.get("published_at", "")),
                "title":   a["title"][:120],
                "body":    (a.get("description") or "")[:200],
                "tags":    tags or ["Notícia"],
                "section": category,
                "url":     a.get("url", ""),
                "source":  a.get("source", ""),
            })
        summaries[category] = {
            "new_events":      events,
            "key_stats":       {},
            "summary":         f"{len(articles)} artigos encontrados.",
            "_total_articles": len(articles),
        }
    return summaries


def process(articles_by_category: dict, force: str = "auto") -> dict:
    # Se recebeu lista plana (categoria vazia), classifica primeiro
    flat = articles_by_category.get("", [])
    if flat:
        print(f"  📂 Classificando {len(flat)} artigos por categoria...")
        articles_by_category = classify_articles(flat)

    print("\n🧠 Selecionando processador...")

    if force == "ollama" or (force == "auto" and ollama_ok()):
        print("  → Usando Ollama (local)")
        return ollama_process(articles_by_category)

    if force == "gemini" or (force == "auto" and gemini_ok()):
        print("  → Usando Gemini Flash (online)")
        return gemini_process(articles_by_category)

    print("  → Nenhuma IA disponível — usando resumo local sem tradução")
    print("     Para IA local: instale Ollama + 'ollama pull qwen2.5:7b'")
    print("     Para Gemini: adicione GEMINI_API_KEY no .env")
    return _fallback_process(articles_by_category)
