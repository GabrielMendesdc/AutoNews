"""
Processador Gemini Flash (Google AI Studio) — fallback online.

Rate limits do plano FREE:
    - 15 requests por minuto (RPM)
    - 1.500 requests por dia (RPD)
    - 1.000.000 tokens por minuto (TPM)

Com 7 seções e retry, o tempo mínimo seguro entre chamadas é ~5s.
O retry exponencial cuida dos 429 automaticamente.

Crie sua key gratuita em: https://aistudio.google.com/app/apikey
"""
import json
import os
import re
import time
import requests
from dotenv import load_dotenv

load_dotenv()

GEMINI_MODEL = "gemini-2.0-flash"
GEMINI_URL   = (
    f"https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent"
)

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

Regras: máx 3 eventos, máx 2 stats, seja factual e neutro."""


def is_available() -> bool:
    key = os.getenv("GEMINI_API_KEY", "")
    if not key:
        print("  ⚠️  GEMINI_API_KEY não definida no .env")
        return False
    print(f"  ✅ Gemini Flash disponível")
    return True


def _build_context(articles: list[dict]) -> str:
    sorted_arts = sorted(articles, key=lambda a: a.get("published_at", ""), reverse=True)
    parts = []
    for i, a in enumerate(sorted_arts[:8], 1):
        body = (a.get("full_text") or a.get("content") or a.get("description") or "")[:350]
        parts.append(
            f"[{i}] {a.get('source','')} | {a.get('published_at','')[:10]} | score={a.get('_relevance_score',0)}\n"
            f"Título: {a.get('title','')}\n"
            f"Texto: {body}\n"
            f"URL: {a.get('url','')}"
        )
    return "\n\n---\n\n".join(parts)


def _call_gemini(prompt: str, key: str) -> dict | None:
    """Chama a API com retry exponencial em caso de 429."""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature":      0.2,
            "maxOutputTokens":  1200,
            "responseMimeType": "application/json",
        },
    }
    max_retries = 5
    wait        = 15   # segundos — aumenta exponencialmente a cada retry

    for attempt in range(1, max_retries + 1):
        try:
            r = requests.post(
                GEMINI_URL, params={"key": key},
                json=payload, timeout=45,
            )

            if r.status_code == 429:
                # Tenta pegar o retry-after do header, senão usa backoff
                retry_after = int(r.headers.get("Retry-After", wait))
                actual_wait = max(retry_after, wait)
                if attempt < max_retries:
                    print(f"    ⏳ Rate limit (429) — aguardando {actual_wait}s "
                          f"(tentativa {attempt}/{max_retries})...")
                    time.sleep(actual_wait)
                    wait = min(wait * 2, 120)   # cap em 120s
                    continue
                else:
                    print(f"    ✗ Rate limit após {max_retries} tentativas")
                    return None

            r.raise_for_status()
            data = r.json()
            raw  = (
                data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                    .strip()
            )
            if not raw:
                print("    ✗ Gemini retornou resposta vazia")
                return None

            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.MULTILINE).strip()
            return json.loads(raw)

        except json.JSONDecodeError as e:
            print(f"    ✗ JSON inválido: {e}")
            return None
        except requests.RequestException as e:
            if attempt < max_retries:
                print(f"    ⚠️  Erro (tentativa {attempt}): {e} — retry em {wait}s")
                time.sleep(wait)
                wait = min(wait * 2, 120)
            else:
                print(f"    ✗ Erro após {max_retries} tentativas: {e}")
                return None

    return None


def process(articles_by_category: dict[str, list[dict]]) -> dict[str, dict]:
    """Processa com Gemini Flash. Respeita rate limit com sleep entre seções."""
    key = os.getenv("GEMINI_API_KEY", "")
    summaries = {}

    for idx, (category, articles) in enumerate(articles_by_category.items()):
        if not articles:
            continue

        # Pausa de 5s entre seções para não estourar os 15 RPM
        # (seguro para 7 seções = 35s total, bem abaixo do limite de 60s/15req)
        if idx > 0:
            print(f"    ⏸  Aguardando 5s (rate limit Gemini free: 15 req/min)...")
            time.sleep(5)

        print(f"  ✨ Gemini [{category}] — {len(articles)} artigos...")

        for a in articles:
            a["_orig_category"] = category

        prompt = PROMPT_TEMPLATE.format(
            section_desc = SECTION_DESCRIPTIONS.get(category, category),
            context      = _build_context(articles),
            valid_tags   = str(VALID_TAGS),
            category     = category,
        )

        result = _call_gemini(prompt, key)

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
            print(f"    ✓ {len(result.get('new_events', []))} evento(s)")
        else:
            print(f"    ✗ Falha em [{category}]")

    return summaries
