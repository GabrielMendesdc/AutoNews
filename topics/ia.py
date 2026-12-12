"""Tema: Radar de IA — notícias do mundo da inteligência artificial, com foco no Claude/Anthropic.

Páginas em pages/ia/ (servidas em /AutoNews/ia/), cache em cache/ia/.
Rodar: python main.py --topic ia
"""
from topics import BASE_DIR

NAME        = "Radar de IA"
PAGES_DIR   = BASE_DIR / "pages" / "ia"   # servido em /AutoNews/ia/
CACHE_DIR   = BASE_DIR / "cache" / "ia"
START_DATE  = "2026-11-28"          # primeiro run busca desde aqui (limitado a 29 dias pela NewsAPI free)
HISTORY_LIMIT = 30                  # acumula até 30 notícias por página (mais novas no topo)
TIMELINE_AGGREGATE = True           # a Linha do Tempo recebe as notícias de todas as seções

# ── Busca ─────────────────────────────────────────────────────────────────────
# Cada query custa 1 request da NewsAPI (plano free: 100/dia, somando todos os temas).
DIAGNOSE_QUERY = "Anthropic OR OpenAI"

SEARCH_QUERIES = [
    # Claude & Anthropic
    "Anthropic Claude",
    '"Claude Code"',
    "Anthropic AND (model OR launch OR release)",
    "Anthropic AND (funding OR valuation OR revenue OR deal)",
    '"Claude Opus" OR "Claude Sonnet" OR "Claude Haiku"',
    # Modelos e laboratórios
    "OpenAI GPT model",
    "ChatGPT new feature",
    "Google Gemini AI model",
    "Meta Llama AI",
    "xAI Grok",
    "DeepSeek AI model",
    "Mistral AI",
    '"open source" AI model',
    # Ferramentas e agentes
    '"AI agents"',
    '"AI coding" OR "coding assistant"',
    '"Model Context Protocol"',
    # Mercado
    '"AI startup" funding',
    "Nvidia AI chips",
    '"AI data center"',
    # Regulação e segurança
    '"AI regulation" OR "AI Act"',
    '"AI safety"',
    "AI copyright lawsuit",
]

# Sites que não são jornalismo (pacotes, repositórios, lojas) — ignorados na busca
EXCLUDE_DOMAINS = ["pypi.org", "github.com", "amazon.com", "npmjs.com", "huggingface.co"]

# ── Relevância ────────────────────────────────────────────────────────────────
# Palavras com até 3 letras ("ai", "llm", "gpt") só batem como palavra inteira;
# as maiores batem também como prefixo ("agent" pega "agents", "agentic").
REQUIRED_KEYWORDS = [
    "ai", "artificial intelligence", "llm", "llms", "language model",
    "chatbot", "openai", "anthropic", "claude", "chatgpt", "gemini", "deepmind",
    "machine learning", "generative", "copilot", "grok", "deepseek", "mistral",
    "gpt", "agentic", "hugging face",
]

RELEVANCE_KEYWORDS = {
    "anthropic": 4, "claude": 3, "claude code": 3,
    "openai": 3, "chatgpt": 3, "gpt": 2, "gemini": 2, "deepmind": 3,
    "llm": 3, "llms": 3, "language model": 3, "artificial intelligence": 3, "ai": 2,
    "model": 1, "agent": 2, "agentic": 3, "chatbot": 2, "generative": 2,
    "training": 1, "inference": 2, "benchmark": 2, "open-weight": 3, "open source": 1,
    "nvidia": 2, "gpu": 2, "data center": 2, "compute": 1,
    "regulation": 1, "safety": 1, "alignment": 2,
    "copilot": 2, "grok": 2, "llama": 1, "deepseek": 3, "mistral": 2, "qwen": 2,
    "hugging face": 3, "machine learning": 2, "neural": 2, "reasoning": 1,
    "coding": 1, "mcp": 3, "model context protocol": 3,
    "startup": 1, "funding": 1, "launch": 1, "release": 1,
}

BLACKLIST_KEYWORDS = [
    "horoscope", "zodiac", "astrology", "claude monet", "jean-claude", "van damme",
    "fantasy football", "box office", "celebrity",
    "best deals", "deal of the day", "black friday", "cyber monday", "coupon",
    "discount code", "promo code",
]

RELEVANCE_MIN_SCORE = 5

# ── Seções ────────────────────────────────────────────────────────────────────
SECTION_PAGE_MAP = {
    "timeline":    "timeline.html",
    "anthropic":   "anthropic.html",
    "modelos":     "modelos.html",
    "ferramentas": "ferramentas.html",
    "mercado":     "mercado.html",
    "regulacao":   "regulacao.html",
}

SECTION_DESCRIPTIONS = {
    "timeline":    "Linha do Tempo — as notícias mais importantes de IA em ordem cronológica",
    "anthropic":   "Claude & Anthropic — novos modelos Claude, Claude Code, produtos, pesquisa, parcerias e negócios da Anthropic",
    "modelos":     "Modelos & Lançamentos — novos modelos de IA (OpenAI, Google, Meta, xAI, DeepSeek, Mistral etc.), benchmarks e capacidades",
    "ferramentas": "Ferramentas & Agentes — agentes de IA, assistentes de programação, apps, APIs e integrações",
    "mercado":     "Mercado & Investimentos — rodadas de investimento, aquisições, chips, data centers e receita das empresas de IA",
    "regulacao":   "Regulação & Segurança — leis, processos, direitos autorais, segurança e ética em IA",
}

# Qualquer notícia que cite Anthropic/Claude vai para a página do Claude,
# mesmo que fale de investimento ou regulação.
CATEGORY_PRIORITY = [
    ("anthropic", ["anthropic", "claude"]),
]
CATEGORY_KEYWORDS = {
    "modelos":     ["gpt", "gemini", "llama", "grok", "deepseek", "mistral", "qwen", "model",
                    "release", "launch", "benchmark", "multimodal", "reasoning", "open-weight"],
    "ferramentas": ["agent", "agentic", "coding", "developer", "copilot", "cursor", "api", "sdk",
                    "plugin", "app", "feature", "tool", "assistant", "browser", "mcp"],
    "mercado":     ["funding", "raise", "valuation", "billion", "investment", "investor", "ipo",
                    "acquisition", "acquire", "revenue", "nvidia", "chip", "gpu", "data center",
                    "stock", "shares"],
    "regulacao":   ["regulation", "regulator", "law", "lawsuit", "court", "copyright", "ban",
                    "act", "policy", "senate", "congress", "eu", "safety", "risk", "ethics",
                    "privacy", "government"],
}

# ── Tags ──────────────────────────────────────────────────────────────────────
VALID_TAGS = ["Anthropic", "OpenAI", "Google", "Meta", "xAI", "Open Source",
              "Lançamento", "Agentes", "Mercado", "Regulação", "Segurança", "Pesquisa"]

TAG_CLASS_MAP = {
    "Anthropic":   "tag-orange",
    "OpenAI":      "tag-neutral",
    "Google":      "tag-us",
    "Meta":        "tag-us",
    "xAI":         "tag-neutral",
    "Open Source": "tag-neutral",
    "Lançamento":  "tag-il",
    "Agentes":     "tag-neutral",
    "Mercado":     "tag-il",
    "Regulação":   "tag-ir",
    "Segurança":   "tag-ir",
    "Pesquisa":    "tag-neutral",
    "Notícia":     "tag-neutral",
}

FALLBACK_TAG_RULES = {
    "Anthropic": ["anthropic", "claude"],
    "OpenAI":    ["openai", "chatgpt", "gpt"],
    "Google":    ["google", "gemini", "deepmind"],
    "Meta":      ["meta ", "llama"],
    "xAI":       ["xai", "grok"],
}

GENERIC_WORDS = {"ia", "ai", "inteligência", "inteligencia", "artificial", "x", "vs", "e",
                 "and", "nova", "novo", "notícia", "noticia", "openai", "anthropic",
                 "google", "claude", "chatgpt"}

# ── Prompt ────────────────────────────────────────────────────────────────────
PROMPT_ROLE    = "um jornalista de tecnologia especializado em inteligência artificial"
PROMPT_SUBJECT = "o mundo da inteligência artificial (com atenção especial ao Claude e à Anthropic)"

SPECIAL_TARGETS_SECTION = None
