"""Tema: conflito Irã/EUA/Israel 2026 (o monitor original, em /AutoNews/pages/)."""
from topics import BASE_DIR

NAME        = "Conflito Irã/EUA/Israel 2026"
PAGES_DIR   = BASE_DIR / "pages"
CACHE_DIR   = BASE_DIR / "cache"
START_DATE  = "2026-02-27"          # primeiro run busca desde aqui (limitado a 29 dias pela NewsAPI free)
HISTORY_LIMIT = 0                   # 0 = cada run substitui as "Atualizações Recentes" (comportamento original)

# ── Busca ─────────────────────────────────────────────────────────────────────
DIAGNOSE_QUERY = "Iran war 2026"

SEARCH_QUERIES = [
    # Operações militares
    "Iran missile attack base 2026",
    "Israel airstrike Iran 2026",
    "US military strike Iran 2026",
    "IRGC ballistic missile launch 2026",
    "Iran drone swarm attack 2026",
    "Israel F-35 strike Tehran 2026",
    "US B-2 bomber Iran 2026",
    # Alvos específicos
    "Iran nuclear facility attack 2026",
    "Iran oil refinery attack 2026",
    "Iran desalination plant drone 2026",
    "Bahrain fifth fleet attack 2026",
    "Al Udeid base Qatar missile 2026",
    "Ali al-Salem Kuwait attack 2026",
    "RAF Akrotiri Cyprus drone 2026",
    # Balanço e perdas
    "Iran casualties military 2026",
    "Israel casualties Iran war 2026",
    "Iran war civilian deaths 2026",
    "Khamenei killed strike 2026",
    "Iran navy ship sunk 2026",
    # Custos e arsenais
    "Shahed drone cost Iran 2026",
    "Patriot THAAD intercept cost 2026",
    "Iron Dome Arrow intercept 2026",
    "Iran missile inventory depleted 2026",
    # Aliados e geopolítica
    "Saudi Arabia Iran war 2026",
    "Gulf states Iran conflict 2026",
    "NATO Article 5 Iran 2026",
    "Russia China Iran war 2026",
    "Hezbollah Lebanon Iran war 2026",
    "Houthis Yemen Iran 2026",
    # Estratégia e diplomacia
    "Iran regime change Trump 2026",
    "Iran ceasefire negotiations 2026",
    "Iran nuclear deal collapse 2026",
    "IAEA Iran nuclear inspection 2026",
    "Iran war strategy asymmetric 2026",
    # Incursões terrestres
    "Israel ground operation Lebanon 2026",
    "IDF 91st division Lebanon 2026",
    "Hezbollah rocket Israel 2026",
]

# ── Relevância ────────────────────────────────────────────────────────────────
# Palavras com até 3 letras só batem como palavra inteira; as maiores batem
# também como prefixo ("iran" pega "iranian").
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

# ── Seções ────────────────────────────────────────────────────────────────────
# seção → arquivo HTML em PAGES_DIR
SECTION_PAGE_MAP = {
    "timeline":   "timeline.html",
    "custos":     "custos.html",
    "aliados":    "aliados.html",
    "alvos":      "alvos.html",
    "vitimas":    "vitimas.html",
    "estrategia": "estrategia.html",
    "incursoes":  "incursoes.html",
}

SECTION_DESCRIPTIONS = {
    "timeline":   "Linha do Tempo — eventos cronológicos do conflito",
    "custos":     "Custos Balísticos — preços de mísseis, drones e sistemas de defesa",
    "aliados":    "Aliados & Posicionamentos — quem apoia cada lado e como",
    "alvos":      "Alvos Atacados — classificados por país atacante e tipo de alvo",
    "vitimas":    "Vítimas — mortos e feridos por país",
    "estrategia": "Estratégia Militar — doutrina e táticas de cada lado",
    "incursoes":  "Incursões Militares — operações específicas realizadas",
}

# Classificação por palavra-chave (título + descrição). Sem match → "timeline".
CATEGORY_PRIORITY = []   # (seção, [palavras]) que ganham direto, antes da contagem
CATEGORY_KEYWORDS = {
    "timeline":   ["attack", "strike", "launch", "killed", "war", "offensive", "operation"],
    "custos":     ["cost", "billion", "million", "price", "budget", "expense", "interceptor"],
    "aliados":    ["ally", "allies", "nato", "support", "saudi", "gulf", "russia", "china"],
    "alvos":      ["target", "hit", "destroyed", "facility", "base", "nuclear", "refinery", "port"],
    "vitimas":    ["casualties", "killed", "dead", "wounded", "civilian", "deaths", "victims"],
    "estrategia": ["strategy", "doctrine", "tactic", "asymmetric", "deterrence", "plan"],
    "incursoes":  ["ground", "troops", "incursion", "advance", "division", "infantry", "idf"],
}

# ── Tags ──────────────────────────────────────────────────────────────────────
VALID_TAGS = ["EUA", "Israel", "Irã", "Líbano", "NATO", "Golfo", "Escalada", "Diplomacia"]

TAG_CLASS_MAP = {
    "Irã":       "tag-ir",
    "Israel":    "tag-il",
    "EUA":       "tag-us",
    "Líbano":    "tag-neutral",
    "NATO":      "tag-neutral",
    "Golfo":     "tag-neutral",
    "Diplomacia":"tag-neutral",
    "Escalada":  "tag-orange",
    "Notícia":   "tag-neutral",
}

# Tags do modo sem IA: tag → palavras no título
FALLBACK_TAG_RULES = {
    "Irã":    ["iran", "irgc", "tehran"],
    "Israel": ["israel", "idf"],
    "EUA":    ["us ", "usa", "trump"],
}

# Palavras que não contam para decidir se um título é genérico ("EUA x Irã")
GENERIC_WORDS = {"eua", "us", "usa", "irã", "ira", "iran", "israel", "líbano", "libano",
                 "lebanon", "golfo", "gulf", "nato", "otan", "x", "vs", "e", "and"}

# ── Prompt ────────────────────────────────────────────────────────────────────
PROMPT_ROLE    = "um analista de conflitos internacionais"
PROMPT_SUBJECT = "o conflito Irã/EUA/Israel (iniciado em 27 Fev 2026)"

# Seção com prompt próprio (alvos por atacante/categoria) — só o Ollama usa
SPECIAL_TARGETS_SECTION = "alvos"

# A Linha do Tempo recebe só os artigos classificados como "timeline"
TIMELINE_AGGREGATE = False
