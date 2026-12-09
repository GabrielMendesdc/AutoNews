"""
Scraper NewsAPI + enriquecimento via BeautifulSoup.

Melhorias v2:
- Queries sem categoria — classificação acontece DEPOIS (pelo processor)
- Dedup robusto: por URL + por título similar (evita mesma notícia de fontes diferentes)
- Enriquecimento mais agressivo: pega até 3.000 chars de texto limpo
- Queries mais específicas e rotativas para reduzir redundância
- seen_urls do pipeline_state usado pra nunca rebuscar artigo já processado

Uso standalone:
    python -m scraper.newsapi
"""
import os
import re
import time
import hashlib
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

from processor.relevance import filter_relevant

load_dotenv()

NEWSAPI_KEY   = os.getenv("NEWSAPI_KEY", "")
MAX_PER_QUERY = 20

# ── Queries sem categoria ─────────────────────────────────────────────────────
# A CATEGORIA é atribuída pelo processor depois — aqui só buscamos artigos.
# Cada query foca num ângulo diferente pra minimizar redundância.

SEARCH_QUERIES = [
    # ── Operações militares ───────────────────────────────────────────────────
    "Iran missile attack base 2026",
    "Israel airstrike Iran 2026",
    "US military strike Iran 2026",
    "IRGC ballistic missile launch 2026",
    "Iran drone swarm attack 2026",
    "Israel F-35 strike Tehran 2026",
    "US B-2 bomber Iran 2026",

    # ── Alvos específicos ─────────────────────────────────────────────────────
    "Iran nuclear facility attack 2026",
    "Iran oil refinery attack 2026",
    "Iran desalination plant drone 2026",
    "Bahrain fifth fleet attack 2026",
    "Al Udeid base Qatar missile 2026",
    "Ali al-Salem Kuwait attack 2026",
    "RAF Akrotiri Cyprus drone 2026",

    # ── Balanço e perdas ──────────────────────────────────────────────────────
    "Iran casualties military 2026",
    "Israel casualties Iran war 2026",
    "Iran war civilian deaths 2026",
    "Khamenei killed strike 2026",
    "Iran navy ship sunk 2026",

    # ── Custos e arsenais ─────────────────────────────────────────────────────
    "Shahed drone cost Iran 2026",
    "Patriot THAAD intercept cost 2026",
    "Iron Dome Arrow intercept 2026",
    "Iran missile inventory depleted 2026",

    # ── Aliados e geopolítica ─────────────────────────────────────────────────
    "Saudi Arabia Iran war 2026",
    "Gulf states Iran conflict 2026",
    "NATO Article 5 Iran 2026",
    "Russia China Iran war 2026",
    "Hezbollah Lebanon Iran war 2026",
    "Houthis Yemen Iran 2026",

    # ── Estratégia e diplomacia ───────────────────────────────────────────────
    "Iran regime change Trump 2026",
    "Iran ceasefire negotiations 2026",
    "Iran nuclear deal collapse 2026",
    "IAEA Iran nuclear inspection 2026",
    "Iran war strategy asymmetric 2026",

    # ── Incursões terrestres ──────────────────────────────────────────────────
    "Israel ground operation Lebanon 2026",
    "IDF 91st division Lebanon 2026",
    "Hezbollah rocket Israel 2026",
]


# ─── Diagnóstico ──────────────────────────────────────────────────────────────

def diagnose(from_date: str) -> bool:
    print("\n🔬 Diagnóstico NewsAPI...")
    params = {
        "q": "Iran war 2026", "from": from_date,
        "language": "en", "pageSize": 3, "apiKey": NEWSAPI_KEY,
    }
    try:
        r = requests.get("https://newsapi.org/v2/everything", params=params, timeout=15)
        d = r.json()
        if d.get("status") == "ok":
            print(f"  ✅ API OK — {d.get('totalResults', 0)} resultados disponíveis")
            return True
        code, msg = d.get("code", ""), d.get("message", "")
        if code == "rateLimited":
            print(f"  ⚠️  Rate limit — aguarde alguns minutos")
        elif "apiKey" in code:
            print(f"  ❌ Key inválida: {code} — {msg}")
        else:
            print(f"  ❌ Erro: {code} — {msg}")
        return False
    except requests.RequestException as e:
        print(f"  ❌ Conexão: {e}")
        return False


# ─── Fetch individual ─────────────────────────────────────────────────────────

def _fetch_one(query: str, from_date: str) -> list[dict]:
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
                if a.get("title") not in ("[Removed]", None, "")
                and a.get("url")]

        if arts:
            print(f"  ✓ '{query}' → {len(arts)} artigos")

        return [{
            "category":     "",           # classificado pelo processor depois
            "title":        a.get("title", ""),
            "description":  a.get("description", "") or "",
            "content":      a.get("content", "") or "",
            "url":          a.get("url", ""),
            "source":       a.get("source", {}).get("name", ""),
            "published_at": a.get("publishedAt", ""),
            "query":        query,        # guarda qual query encontrou o artigo
        } for a in arts]

    except requests.RequestException as e:
        print(f"  ✗ Erro em '{query}': {e}")
        return []


# ─── Dedup robusto ────────────────────────────────────────────────────────────

def _title_fingerprint(title: str) -> str:
    """Hash dos primeiros 60 chars do título normalizado.
    Detecta mesma notícia publicada em fontes diferentes."""
    normalized = re.sub(r"[^a-z0-9 ]", "", title.lower().strip())[:60]
    return hashlib.md5(normalized.encode()).hexdigest()


def _dedup(articles: list[dict], seen_urls: set = None) -> list[dict]:
    """
    Remove duplicatas por:
    1. URL exata — inclui seen_urls do pipeline (artigos já processados)
    2. Fingerprint do título — mesma notícia em fontes diferentes
    """
    seen_urls = set(seen_urls or set())
    seen_fps  = set()
    result    = []

    for art in articles:
        url = art.get("url", "")
        fp  = _title_fingerprint(art.get("title", ""))

        if url in seen_urls:
            continue
        if fp in seen_fps:
            continue

        seen_urls.add(url)
        seen_fps.add(fp)
        result.append(art)

    return result


# ─── Enriquecimento ───────────────────────────────────────────────────────────

_ENRICH_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

_CONTENT_SELECTORS = [
    "article",
    "[class*='article-body']",
    "[class*='story-body']",
    "[class*='article__body']",
    "[class*='post-content']",
    "[class*='entry-content']",
    "[itemprop='articleBody']",
    "main",
]


def _extract_text(soup: BeautifulSoup) -> str:
    """Extrai texto editorial limpo, priorizando seletores de conteúdo."""
    for tag in soup(["script", "style", "nav", "footer", "header",
                     "aside", "figure", "figcaption", "form"]):
        tag.decompose()
    # Remove blocos de anúncio/cookie por classe
    for tag in soup.find_all(class_=re.compile(r"ad|cookie|popup|banner|promo", re.I)):
        tag.decompose()

    for sel in _CONTENT_SELECTORS:
        node = soup.select_one(sel)
        if node:
            text = node.get_text(separator=" ", strip=True)
            if len(text) > 200:
                return text

    return soup.get_text(separator=" ", strip=True)


def _clean_text(text: str) -> str:
    text = re.sub(r"\s{2,}", " ", text)
    text = re.sub(r"(\. ){3,}", "... ", text)
    return text.strip()


def _enrich(articles: list[dict], limit: int = 30) -> list[dict]:
    """
    Scraping do texto completo dos artigos mais relevantes.
    Salva até 3.000 chars em full_text — suficiente pro Ollama
    e pro collapse da timeline no site.
    """
    to_enrich = [a for a in articles if not a.get("full_text")][:limit]
    print(f"\n🔍 Enriquecendo {len(to_enrich)} artigos com texto completo...")

    for i, art in enumerate(to_enrich):
        url = art.get("url", "")
        if not url:
            continue
        try:
            r = requests.get(
                url, headers=_ENRICH_HEADERS,
                timeout=12, allow_redirects=True
            )
            r.raise_for_status()

            if len(r.text) < 500:
                # Provavelmente redirect de paywall
                art["full_text"] = art.get("description", "")
                continue

            soup = BeautifulSoup(r.text, "html.parser")
            raw  = _extract_text(soup)
            text = _clean_text(raw)

            art["full_text"] = text[:3000]

            quality = "✓✓" if len(text) > 800 else "✓ "
            print(f"  {quality} [{i+1:2}/{len(to_enrich)}] "
                  f"{art['source']:25} {len(art['full_text'])} chars")

        except requests.HTTPError as e:
            status = e.response.status_code if e.response else "?"
            label  = "bloqueado" if status in (401, 403, 429) else f"HTTP {status}"
            print(f"  ⛔ [{i+1:2}/{len(to_enrich)}] {art['source']:25} {label}")
            art["full_text"] = art.get("description", "")
        except Exception:
            art["full_text"] = art.get("description", "")

        time.sleep(0.4)

    return articles


# ─── Fetch principal ──────────────────────────────────────────────────────────

def fetch_all(from_date: str, enrich: bool = True,
              seen_urls: set = None) -> list[dict]:
    """
    Busca todas as queries, deduplica contra seen_urls do pipeline,
    filtra por relevância e enriquece com texto completo.

    CATEGORIA não é atribuída aqui — fica vazia para ser classificada
    pelo processor, o que dá mais controle e evita artigos presos
    numa categoria errada.
    """
    if not diagnose(from_date):
        return []

    seen_urls = seen_urls or set()
    raw_all   = []

    print(f"\n📡 Buscando {len(SEARCH_QUERIES)} queries...")
    for q in SEARCH_QUERIES:
        arts = _fetch_one(q, from_date)
        raw_all.extend(arts)
        time.sleep(0.5)

    print(f"\n  Bruto: {len(raw_all)} artigos (com duplicatas)")

    unique = _dedup(raw_all, seen_urls=seen_urls)
    print(f"  Únicos: {len(unique)} artigos após dedup")

    relevant = filter_relevant(unique)
    print(f"  Relevantes: {len(relevant)} artigos")

    if not relevant:
        return []

    if enrich:
        relevant = _enrich(relevant, limit=30)

    print(f"\n  ✅ Total final: {len(relevant)} artigos prontos para processamento")
    return relevant


# ─── Standalone ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    from utils.cache import load_state, save_raw
    from utils.date_utils import get_from_date
    state = load_state()
    seen  = set(state.get("seen_urls", []))
    arts  = fetch_all(get_from_date(state), seen_urls=seen)
    save_raw(arts)
