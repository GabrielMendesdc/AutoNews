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


# ─── Pós-processamento: confiabilidade dos eventos gerados pela IA ───────────

import re as _re

_COUNTRY_WORDS = {"eua", "us", "usa", "irã", "ira", "iran", "israel", "líbano", "libano",
                  "lebanon", "golfo", "gulf", "nato", "otan", "x", "vs", "e", "and"}
_EN_WORDS = {"the", "of", "and", "to", "in", "with", "for", "amid", "is", "on", "as",
             "after", "over", "joining", "forces", "warning", "leaving", "says", "war"}
_PT_WORDS = {"de", "da", "do", "das", "dos", "e", "em", "com", "para", "no", "na", "os",
             "as", "um", "uma", "sobre", "contra", "após", "pelo", "pela", "guerra"}


def _words(text: str) -> list[str]:
    return _re.findall(r"[a-zà-ú]+", (text or "").lower())


def _is_generic(title: str) -> bool:
    """'EUA/Irã', 'Irã x Israel', 'Conflito' → genérico demais."""
    meaningful = [w for w in _words(title) if w not in _COUNTRY_WORDS]
    return len(title.strip()) < 12 or len(meaningful) < 2


def _looks_english(text: str) -> bool:
    w = _words(text)
    en = sum(1 for x in w if x in _EN_WORDS)
    pt = sum(1 for x in w if x in _PT_WORDS)
    return en >= 2 and en > pt


def _find_source(ev: dict, articles: list[dict]) -> dict | None:
    url = (ev.get("url") or "").strip()
    if url:
        for a in articles:
            if a.get("url") == url:
                return a
    t = (ev.get("title") or "")[:25].lower()
    if t:
        for a in articles:
            if t in (a.get("title") or "").lower():
                return a
    return None


_ATACANTES  = {"EUA", "Israel", "Irã", "Hezbollah"}
_CATEGORIAS = {"militar", "nuclear", "infraestrutura", "civil"}


def _postprocess_targets(summ: dict, articles: list[dict], all_articles: list[dict]):
    """Alvos: exige artigo de origem (pela URL), usa a data real, descarta inglês/inválidos."""
    from utils.date_utils import format_date_pt
    kept, dropped = [], []
    for t in summ.get("new_targets") or []:
        url = (t.get("url") or "").strip()
        src = next((a for a in articles + all_articles if url and a.get("url") == url), None)
        nome = (t.get("nome") or "").strip()
        reason = None
        if not src:
            reason = "sem artigo de origem"
        elif t.get("atacante") not in _ATACANTES or t.get("categoria") not in _CATEGORIAS:
            reason = "atacante/categoria inválido"
        elif len(nome) < 4 or _looks_english(nome) or _looks_english(t.get("descricao", "")):
            reason = "nome vazio ou em inglês"
        if reason:
            dropped.append(f"{nome[:40]!r} ({reason})")
            continue
        t["source"] = src.get("source", "")
        t["date"]   = format_date_pt(src.get("published_at", "")) or ""
        kept.append(t)
    # Mesmo alvo (URL ou nome) com atacantes diferentes = modelo confuso → descarta todos
    by_key: dict[str, set] = {}
    for t in kept:
        for key in (t.get("url"), (t.get("nome") or "").lower()):
            if key:
                by_key.setdefault(key, set()).add(t.get("atacante"))
    ambiguous = {k for k, atks in by_key.items() if len(atks) > 1}
    final = [t for t in kept if t.get("url") not in ambiguous
             and (t.get("nome") or "").lower() not in ambiguous]
    if len(final) < len(kept):
        dropped.append(f"{len(kept) - len(final)} com atacante contraditório")
    kept = final
    summ["new_targets"] = kept
    summ.pop("stat_updates", None)      # números não são mais atualizados pela IA
    summ.pop("summary_updates", None)
    if dropped:
        print("    🧹 [alvos] descartados: " + "; ".join(dropped))


def _postprocess(summaries: dict, articles_by_category: dict, check_language: bool) -> dict:
    """
    - Liga cada evento ao artigo de origem (URL ou título) e usa a DATA REAL dele
      (o modelo pequeno inventava datas como '7 Mar' para notícias de dezembro).
    - Descarta eventos sem artigo de origem verificável.
    - Descarta títulos genéricos ('EUA/Irã') e, para saída de IA, textos em inglês.
    """
    from utils.date_utils import format_date_pt

    all_articles = [a for arts in articles_by_category.values() for a in arts]
    for cat, summ in summaries.items():
        if isinstance(summ, dict) and "new_targets" in summ:
            _postprocess_targets(summ, articles_by_category.get(cat, []), all_articles)
            continue
        if not isinstance(summ, dict) or "new_events" not in summ:
            continue
        kept, dropped = [], []
        for ev in summ.get("new_events") or []:
            src = _find_source(ev, articles_by_category.get(cat, [])) or _find_source(ev, all_articles)
            title = ev.get("title") or ""
            reason = None
            if not src:
                reason = "sem artigo de origem"
            elif _is_generic(title):
                reason = "título genérico"
            elif check_language and (_looks_english(title) or _looks_english(ev.get("body", ""))):
                reason = "em inglês"
            if reason:
                dropped.append(f"{title[:40]!r} ({reason})")
                continue
            ev["url"]    = src.get("url", "")
            ev["source"] = src.get("source", "") or ev.get("source", "")
            ev["_iso"]   = src.get("published_at", "")
            ev["date"]   = format_date_pt(ev["_iso"]) if ev["_iso"] else ev.get("date", "")
            kept.append(ev)
        summ["new_events"] = kept
        if dropped:
            print(f"    🧹 [{cat}] descartados: " + "; ".join(dropped))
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
        return _postprocess(ollama_process(articles_by_category), articles_by_category, True)

    if force == "gemini" or (force == "auto" and gemini_ok()):
        print("  → Usando Gemini Flash (online)")
        return _postprocess(gemini_process(articles_by_category), articles_by_category, True)

    print("  → Nenhuma IA disponível — usando resumo local sem tradução")
    print("     Para IA local: instale Ollama + 'ollama pull qwen2.5:7b'")
    print("     Para Gemini: adicione GEMINI_API_KEY no .env")
    return _postprocess(_fallback_process(articles_by_category), articles_by_category, False)
