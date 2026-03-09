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
    "alvos":      "Locais Atacados — alvos militares, civis e infraestrutura atingidos",
    "vitimas":    "Vítimas — mortos e feridos por país",
    "estrategia": "Estratégia Militar — doutrina e táticas de cada lado",
    "incursoes":  "Incursões Militares — operações específicas realizadas",
}

VALID_TAGS = ["EUA", "Israel", "Irã", "Líbano", "NATO", "Golfo", "Escalada", "Diplomacia"]

PROMPT_TEMPLATE = """\
Você é um analista de conflitos internacionais. Analise as notícias abaixo sobre o conflito Irã/EUA/Israel (iniciado em 27 Fev 2026) e gere um resumo estruturado para a seção "{section_desc}" de um infográfico jornalístico em PORTUGUÊS BRASILEIRO.

NOTÍCIAS (mais recentes primeiro):
{context}
No campo title: NUNCA use emojis de bandeira (🇺🇸🇮🇱🇮🇷). Use apenas texto puro.
RESPONDA APENAS COM JSON VÁLIDO — sem texto antes ou depois, sem markdown, sem ```:
{{
  "new_events": [
    {{
      "date": "D Mês em português (ex: 7 Mar)",
      "title": "Manchete em português, máx 100 chars",
      "body": "Resumo em 2-3 frases em português. Inclua números, locais e atores.",
      "tags": {valid_tags},
      "section": "{category}",
      "url": "url do artigo original",
      "source": "nome da fonte"
    }}
  ],
  "key_stats": {{"nome": "valor"}},
  "summary": "1-2 frases resumindo o estado atual desta seção."
}}

Regras: máx 3 eventos, máx 2 stats, seja factual e neutro, priorize fatos concretos."""


def is_available() -> bool:
    """Verifica se o Ollama está rodando e o modelo está disponível."""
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
            print(f"  ⚠️  Modelos instalados: {models or 'nenhum'}")
        return available
    except requests.ConnectionError:
        print(f"  ⚠️  Ollama não está rodando")
        print(f"  ⚠️  Execute 'ollama serve' em outro terminal")
        return False


def _build_context(articles: list[dict]) -> str:
    sorted_arts = sorted(articles, key=lambda a: a.get("published_at", ""), reverse=True)
    parts = []
    for i, a in enumerate(sorted_arts[:4], 1):
        body = (a.get("full_text") or a.get("content") or a.get("description") or "")[:200]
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
            "num_predict": 600,   # menos tokens = mais rápido
            "num_ctx":     2048,  # contexto menor = menos RAM/VRAM
        },
        "format": "json",
    }
    try:
        r = requests.post(OLLAMA_URL, json=payload, timeout=300)  # 5 min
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


def process(articles_by_category: dict[str, list[dict]]) -> dict[str, dict]:
    """Processa todos os artigos com Ollama local. Sem rate limit."""
    summaries = {}

    for category, articles in articles_by_category.items():
        if not articles:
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
            # Preenche URL/source que o modelo pode ter deixado em branco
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

        # Ollama local não tem rate limit, mas pequena pausa ajuda a não
        # sobrecarregar a GPU entre chamadas grandes
        time.sleep(5)

    return summaries
