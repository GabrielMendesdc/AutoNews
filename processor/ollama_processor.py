"""
Processador local usando Ollama + Qwen2.5-7B-Instruct.

Instalação (1x):
    # 1. Instale Ollama: https://ollama.com/download
    # 2. Baixe o modelo (~4.7GB, cabe em 8GB VRAM):
    ollama pull qwen2.5:7b

    # Alternativas por tamanho:
    # ollama pull qwen2.5:3b    (~2GB — mais rápido, um pouco mais fraco)
    # ollama pull qwen2.5:14b   (~9GB — melhor qualidade, precisa ~12GB VRAM)
    # ollama pull llama3.2:3b   (~2GB — boa alternativa em PT-BR)

Uso:
    ollama serve   # deixa rodando em background (ou vira serviço automático)
    python main.py --only-treat
"""
import json
import re
import time
import requests

OLLAMA_URL   = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:7b"   # mude aqui se usar outro modelo

SECTION_DESCRIPTIONS = {
    "timeline":   "Linha do Tempo — eventos cronológicos do conflito",
    "custos":     "Custos Balísticos — preços de mísseis, drones e sistemas de defesa",
    "aliados":    "Aliados & Posicionamentos — quem apoia cada lado e como",
    "alvos":      "Alvos Atacados — classificados por país atacante e tipo de alvo",
    "vitimas":    "Vítimas — mortos e feridos por país",
    "estrategia": "Estratégia Militar — doutrina e táticas de cada lado",
    "incursoes":  "Incursões Militares — operações específicas realizadas",
}

VALID_TAGS = ["EUA", "Israel", "Irã", "Líbano", "NATO", "Golfo", "Escalada", "Diplomacia"]

PROMPT_TEMPLATE = """\
Você é um analista de conflitos internacionais. Analise as notícias abaixo sobre o conflito Irã/EUA/Israel (iniciado em 27 Fev 2026) e gere um resumo estruturado para a seção "{section_desc}" de um infográfico jornalístico em PORTUGUÊS BRASILEIRO.

NOTÍCIAS (mais recentes primeiro):
{context}

RESPONDA APENAS COM JSON VÁLIDO — sem texto antes ou depois, sem markdown, sem ```:
{{
  "new_events": [
    {{
      "date": "D Mês em português (ex: 7 Mar)",
      "title": "Manchete em português, máx 100 chars",
      "body": "Resumo em 3-4 frases em português. Inclua números, locais, atores e consequências.",
      "detail": "Parágrafo detalhado em português com 6-8 frases explicando contexto, como aconteceu, reações e impacto. Use o texto completo da fonte.",
      "tags": {valid_tags},
      "section": "{category}",
      "url": "url do artigo original",
      "source": "nome da fonte"
    }}
  ],
  "key_stats": {{"nome": "valor"}},
  "summary": "1-2 frases resumindo o estado atual desta seção."
}}

Regras: máx 3 eventos, máx 2 stats, seja factual e neutro, priorize fatos concretos.
- No campo "title": NUNCA use emojis de bandeira. Use apenas texto puro."""

# Prompt especial para alvos — retorna estrutura por atacante + categoria
PROMPT_ALVOS = """\
Você é um analista de conflitos internacionais. Analise as notícias abaixo sobre o conflito Irã/EUA/Israel (iniciado em 27 Fev 2026).

Objetivo: identificar NOVOS alvos atacados e classificá-los por PAÍS ATACANTE e TIPO DE ALVO.

NOTÍCIAS (mais recentes primeiro):
{context}

RESPONDA APENAS COM JSON VÁLIDO — sem texto antes ou depois, sem markdown, sem ```:
{{
  "new_targets": [
    {{
      "atacante": "EUA|Israel|Irã|Hezbollah",
      "categoria": "militar|nuclear|infraestrutura|civil",
      "nome": "Nome do alvo em português, máx 60 chars",
      "descricao": "1-2 frases descrevendo o ataque. Inclua números e localização.",
      "date": "D Mês em português (ex: 7 Mar)",
      "url": "url do artigo original",
      "source": "nome da fonte"
    }}
  ],
  "stat_updates": [
    {{
      "atacante": "EUA|Israel|Irã|Hezbollah",
      "stat_id": "id do stat HTML (ex: stat-us-militar, stat-ir-bases)",
      "novo_valor": "novo valor (ex: 25+)"
    }}
  ],
  "summary_updates": [
    {{
      "atacante": "EUA|Israel|Irã|Hezbollah",
      "summary": "1-2 frases sobre o padrão de alvos deste atacante."
    }}
  ]
}}

IDs de stats disponíveis:
- EUA: stat-us-militar, stat-us-nuclear, stat-us-infra, stat-us-civil
- Israel: stat-il-strikes, stat-il-nuclear, stat-il-infra, stat-il-dahiyeh
- Irã: stat-ir-bases, stat-ir-missiles, stat-ir-drones, stat-ir-civil
- Hezbollah: stat-hzb-mortos

Regras: máx 6 novos alvos, seja factual e neutro, NUNCA use emojis de bandeira."""


def is_available() -> bool:
    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=5)
        models = [m["name"] for m in r.json().get("models", [])]
        base   = OLLAMA_MODEL.split(":")[0]
        available = any(base in m for m in models)
        if available:
            print(f"  ✅ Ollama disponível — modelo: {OLLAMA_MODEL}")
        else:
            print(f"  ⚠️  Ollama rodando mas '{OLLAMA_MODEL}' não encontrado")
            print(f"  ⚠️  Execute: ollama pull {OLLAMA_MODEL}")
        return available
    except requests.ConnectionError:
        print(f"  ⚠️  Ollama não está rodando")
        return False


def _build_context(articles: list, limit: int = 5) -> str:
    sorted_arts = sorted(articles, key=lambda a: a.get("published_at", ""), reverse=True)
    parts = []
    for i, a in enumerate(sorted_arts[:limit], 1):
        body = (a.get("full_text") or a.get("content") or a.get("description") or "")[:600]
        parts.append(
            f"[{i}] {a.get('source','')} | {a.get('published_at','')[:10]}\n"
            f"Título: {a.get('title','')}\n"
            f"Texto: {body}\n"
            f"URL: {a.get('url','')}"
        )
    return "\n\n---\n\n".join(parts)


def _call_ollama(prompt: str) -> dict | None:
    payload = {
        "model":  OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.15,
            "num_predict": 1000,
            "num_ctx":     2048,
        },
        "format": "json",
    }
    try:
        r = requests.post(OLLAMA_URL, json=payload, timeout=300)
        r.raise_for_status()
        raw = r.json().get("response", "").strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.MULTILINE).strip()
        return json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"    ✗ JSON inválido do Ollama: {e}")
        return None
    except requests.RequestException as e:
        print(f"    ✗ Erro Ollama: {e}")
        return None


def _process_alvos(articles: list) -> dict:
    """Processamento especial para seção alvos — retorna new_targets por atacante/categoria."""
    print(f"  🦙 Ollama [alvos — modo especial] — {len(articles)} artigos...")
    prompt = PROMPT_ALVOS.format(context=_build_context(articles, limit=6))
    result = _call_ollama(prompt)

    if not result or "new_targets" not in result:
        print(f"    ✗ Falha no modo alvos")
        return {}

    # Preenche URL/source
    for t in result.get("new_targets", []):
        if not t.get("url"):
            for a in articles:
                if t.get("nome", "")[:20].lower() in a.get("title", "").lower():
                    t["url"]    = a.get("url", "")
                    t["source"] = a.get("source", "")
                    break

    n = len(result.get("new_targets", []))
    print(f"    ✓ {n} novo(s) alvo(s) identificado(s)")
    result["_total_articles"] = len(articles)
    result["_mode"] = "alvos"
    return result


def process(articles_by_category: dict) -> dict:
    """Processa todos os artigos com Ollama local. Sem rate limit."""
    summaries = {}

    for category, articles in articles_by_category.items():
        if not articles:
            continue

        # Seção alvos usa prompt e formato especial
        if category == "alvos":
            result = _process_alvos(articles)
            if result:
                summaries[category] = result
            time.sleep(3)
            continue

        print(f"  🦙 Ollama [{category}] — {len(articles)} artigos...")
        for a in articles:
            a["_orig_category"] = category

        prompt = PROMPT_TEMPLATE.format(
            section_desc = SECTION_DESCRIPTIONS.get(category, category),
            context      = _build_context(articles),
            valid_tags   = str(VALID_TAGS),
            category     = category,
        )

        result = _call_ollama(prompt)

        if result and "new_events" in result:
            for ev in result["new_events"]:
                if not ev.get("url"):
                    for a in articles:
                        if ev.get("title", "")[:25].lower() in a.get("title", "").lower():
                            ev["url"]    = a.get("url", "")
                            ev["source"] = a.get("source", "")
                            break
            result["_total_articles"] = len(articles)
            summaries[category] = result
            n = len(result.get("new_events", []))
            print(f"    ✓ {n} evento(s) gerado(s)")
        else:
            print(f"    ✗ Falha — sem resultado para [{category}]")

        time.sleep(3)

    return summaries
