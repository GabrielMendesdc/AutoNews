"""
Scraper NewsAPI + enriquecimento via BeautifulSoup.

Uso standalone:
    python -m scraper.newsapi
"""
import os
import time
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

from processor.relevance import filter_relevant

load_dotenv()

NEWSAPI_KEY = os.getenv("NEWSAPI_KEY", "")
MAX_PER_QUERY = 10

SEARCH_QUERIES = {
    "timeline":   ["Iran Israel USA war 2026", "Iran attack missile drone 2026"],
    "custos":     ["Iran Shahed drone cost", "Patriot missile interceptor cost Iran"],
    "aliados":    ["Iran war allies Gulf states 2026", "NATO Iran conflict 2026"],
    "alvos":      ["Iran attack targets 2026", "Israel strike Iran nuclear 2026", "Iran drone infrastructure attack Bahrain 2026",],
    "vitimas":    ["Iran war casualties 2026", "Iran Israel civilian deaths 2026"],
    "estrategia": ["Iran military strategy 2026", "Israel Iran war strategy"],
    "incursoes":  ["Iran IRGC incursion 2026", "Israel Lebanon incursion 2026"],
}


def diagnose() -> bool:
    """Testa a API antes de rodar."""
    print("\n🔬 Diagnóstico NewsAPI...")
    params = {"q": "Iran", "from": "2026-02-27", "language": "en",
              "pageSize": 3, "apiKey": NEWSAPI_KEY}
    try:
        r = requests.get("https://newsapi.org/v2/everything", params=params, timeout=15)
        d = r.json()
        if d.get("status") == "ok":
            total = d.get("totalResults", 0)
            print(f"  ✅ API OK — {total} resultados disponíveis")
            return True
        code = d.get("code", "")
        msg  = d.get("message", "")
        if code == "rateLimited":
            print(f"  ⚠️  Rate limit — aguarde alguns minutos")
        elif "apiKey" in code:
            print(f"  ❌ Problema com a key: {code} — {msg}")
            print(f"  ❌ Verifique em https://newsapi.org/account")
        else:
            print(f"  ❌ Erro: {code} — {msg}")
        return False
    except requests.RequestException as e:
        print(f"  ❌ Erro de conexão: {e}")
        return False


def _fetch_one(query: str, category: str, from_date: str) -> list[dict]:
    if not NEWSAPI_KEY:
        print("  ❌ NEWSAPI_KEY não definida no .env")
        return []

    params = {
        "q": query, "from": from_date, "language": "en",
        "sortBy": "publishedAt", "pageSize": MAX_PER_QUERY,
        "apiKey": NEWSAPI_KEY,
    }
    try:
        r = requests.get("https://newsapi.org/v2/everything", params=params, timeout=15)
        r.raise_for_status()
        d = r.json()

        if d.get("status") != "ok":
            print(f"  ✗ '{query}': {d.get('code')} — {d.get('message')}")
            return []

        arts = [a for a in d.get("articles", [])
                if a.get("title") not in ("[Removed]", None, "")]
        print(f"  ✓ '{query}' → {len(arts)} artigos")

        return [{
            "category":    category,
            "title":       a.get("title", ""),
            "description": a.get("description", ""),
            "content":     a.get("content", ""),
            "url":         a.get("url", ""),
            "source":      a.get("source", {}).get("name", ""),
            "published_at": a.get("publishedAt", ""),
        } for a in arts]

    except requests.RequestException as e:
        print(f"  ✗ Erro em '{query}': {e}")
        return []


def _enrich(articles: list[dict], limit: int = 20) -> list[dict]:
    """Scraping leve para pegar texto completo dos artigos mais relevantes."""
    headers = {"User-Agent": "Mozilla/5.0 (compatible; NewsBot/1.0)"}
    for i, art in enumerate(articles[:limit]):
        if not art.get("url"):
            continue
        try:
            r = requests.get(art["url"], headers=headers, timeout=10)
            r.raise_for_status()
            soup = BeautifulSoup(r.text, "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()
            node = soup.find("article") or soup.find(
                class_=__import__("re").compile(r"article|content|story|post"))
            text = (node or soup).get_text(separator=" ", strip=True)
            art["full_text"] = text[:2000]
            print(f"  ✓ [{i+1}] {art['source']} scraped")
        except Exception:
            art["full_text"] = ""
        time.sleep(0.3)
    return articles


def fetch_all(from_date: str, enrich: bool = True) -> list[dict]:
    """Busca todas as categorias, deduplica e filtra por relevância."""
    if not diagnose():
        return []

    all_arts, seen = [], set()
    for category, queries in SEARCH_QUERIES.items():
        print(f"\n📡 [{category}]")
        for q in queries:
            for art in _fetch_one(q, category, from_date):
                if art["url"] and art["url"] not in seen:
                    seen.add(art["url"])
                    all_arts.append(art)
            time.sleep(0.5)

    print(f"\n  Bruto: {len(all_arts)} artigos únicos")
    relevant = filter_relevant(all_arts)

    if enrich and relevant:
        print(f"\n🔍 Enriquecendo {min(20, len(relevant))} artigos com scraping...")
        relevant = _enrich(relevant)

    print(f"  ✅ Total final: {len(relevant)} artigos relevantes")
    return relevant


if __name__ == "__main__":
    from utils.cache import load_state, save_raw
    from utils.date_utils import get_from_date
    state = load_state()
    arts  = fetch_all(get_from_date(state))
    save_raw(arts)
