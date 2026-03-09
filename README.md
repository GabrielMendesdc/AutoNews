# Conflito Irã 2026 — Pipeline de Atualização

Site de inteligência visual com atualização automática via NewsAPI + IA local (Ollama) ou online (Gemini Flash).

## Estrutura

```
iran-war-2026/
├── main.py                       # Entry point com flags CLI
├── .env.example                  # Modelo de configuração
├── css/
│   └── style.css                 # CSS compartilhado por todas as páginas
├── pages/
│   ├── index.html                # Página inicial com cards de navegação
│   ├── timeline.html             # Linha do Tempo
│   ├── custos.html               # Custos Balísticos
│   ├── aliados.html              # Aliados & Posicionamentos
│   ├── alvos.html                # Alvos Atacados
│   ├── vitimas.html              # Vítimas
│   ├── estrategia.html           # Estratégia Militar
│   └── incursoes.html            # Incursões Militares
├── cache/
│   ├── raw_articles.json         # Artigos brutos do scraper
│   ├── processed_articles.json   # Eventos processados pela IA
│   └── pipeline_state.json       # Estado interno (URLs vistas, datas)
├── scraper/
│   └── newsapi.py                # Busca + scraping de conteúdo
├── processor/
│   ├── __init__.py               # Seleção automática de processador
│   ├── ollama_processor.py       # IA local (Qwen2.5-7B)
│   ├── gemini_processor.py       # IA online (Gemini Flash free)
│   └── relevance.py              # Filtro de relevância por score
└── utils/
    ├── __init__.py
    ├── cache.py                  # Leitura/escrita dos JSONs de cache
    ├── date_utils.py             # Data dinâmica para NewsAPI
    └── html_injector.py          # Injeta eventos nas páginas HTML
```

---

## Instalação

```bash
# 1. Dependências Python
pip install requests python-dotenv beautifulsoup4

# 2. Configuração
cp .env.example .env
# Edite .env e cole sua NEWSAPI_KEY

# 3. (Recomendado) IA local — zero rate limit
# Instale Ollama: https://ollama.com/download
ollama pull qwen2.5:7b   # ~4.7GB, cabe em 8GB VRAM
ollama serve              # deixe rodando em background

# 4. (Alternativa) Gemini Flash — online grátis
# Cole GEMINI_API_KEY no .env
# Chave em: https://aistudio.google.com/app/apikey
```

---

## Uso

```bash
# Roda tudo de uma vez (scrape + IA + inject no HTML)
python main.py

# Só busca notícias (não gasta quota de IA)
python main.py --only-scrape

# Só processa artigos já salvos (não gasta NewsAPI)
# Útil para re-testar o processador sem custo
python main.py --only-treat

# Só injeta eventos processados no HTML (sem API nenhuma)
python main.py --only-inject

# Força um processador específico
python main.py --only-treat --force-processor ollama
python main.py --only-treat --force-processor gemini
python main.py --only-treat --force-processor local   # sem IA

# Pula scraping de texto completo (mais rápido)
python main.py --only-scrape --no-enrich

# Ver estado atual do cache
python main.py --status

# Resetar cache (rebusca tudo desde 27 Fev)
python main.py --reset-cache
```

---

## Fluxo recomendado para economizar quota

```
1ª vez:
    python main.py                    → roda tudo

Ajustando o processador:
    python main.py --only-treat       → re-processa sem gastar NewsAPI
    python main.py --only-inject      → re-injeta sem gastar nada

Atualização diária:
    python main.py                    → só busca notícias novas (data dinâmica)
```

---

## Processadores disponíveis

| Processador | Custo | Rate Limit | Qualidade | Setup |
|-------------|-------|------------|-----------|-------|
| Ollama local (qwen2.5:7b) | Zero | Nenhum | ⭐⭐⭐⭐ | Instala Ollama |
| Gemini Flash (Google) | Grátis | 15 req/min | ⭐⭐⭐⭐ | Só chave |
| Local (fallback) | Zero | Nenhum | ⭐⭐ | Nada |

O pipeline detecta automaticamente o que está disponível e usa na ordem acima.

---

## Visualizar o site

Basta abrir `pages/index.html` no browser. Funciona 100% local, sem servidor.
