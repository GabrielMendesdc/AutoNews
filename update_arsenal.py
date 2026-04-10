#!/usr/bin/env python3
"""
update_arsenal.py — Atualiza custos.html com números novos extraídos por IA.

USO:
    python update_arsenal.py

Cole qualquer texto de fonte (ISW, CENTCOM, IDF, Reuters, etc),
pressione Enter duas vezes, e o Ollama extrai os números e atualiza
o arsenal_data.json e o custos.html automaticamente.

FONTES RECOMENDADAS:
    - ISW:     https://understandingwar.org/backgrounder/iran-war
    - CENTCOM: https://centcom.mil/MEDIA/PRESS-RELEASES
    - IDF:     https://idf.il/en/mini-sites/iran-attack
    - Tasnim:  https://tasnimnews.com/en (lado iraniano)
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

import requests

# ─── Configuração ──────────────────────────────────────────────────────────────

OLLAMA_URL    = "http://localhost:11434/api/generate"
OLLAMA_MODEL  = "qwen2.5:7b"
ARSENAL_PATH  = Path("cache/arsenal_data.json")
CUSTOS_PATH   = Path("pages/custos.html")

# ─── Arsenal padrão (base de dados inicial) ───────────────────────────────────

DEFAULT_ARSENAL = {
    "updated": "2026-03-08",
    "source":  "Estimativas iniciais — CSIS, ISW, Reuters",
    "EUA": {
        "total_estimado": "~$4,2B",
        "armas": {
            "Tomahawk":   {"qty": 400,  "unit_cost": "$2,5M",  "subtotal": "~$1,0B"},
            "GBU-57 MOP": {"qty": 30,   "unit_cost": "$3,5M",  "subtotal": "~$105M"},
            "JDAM":       {"qty": 5000, "unit_cost": "$25K",   "subtotal": "~$125M"},
            "PAC-3":      {"qty": 600,  "unit_cost": "$4M",    "subtotal": "~$2,4B"},
            "THAAD":      {"qty": 35,   "unit_cost": "$15M",   "subtotal": "~$525M"},
        }
    },
    "Israel": {
        "total_estimado": "~$3,1B",
        "armas": {
            "Arrow-3":      {"qty": 180,  "unit_cost": "$2,5M", "subtotal": "~$450M"},
            "David's Sling":{"qty": 300,  "unit_cost": "$1M",   "subtotal": "~$300M"},
            "Iron Dome":    {"qty": 2000, "unit_cost": "$50K",  "subtotal": "~$100M"},
            "F-35I strikes":{"qty": 2500, "unit_cost": "$200K", "subtotal": "~$500M"},
            "Jericho":      {"qty": 80,   "unit_cost": "$1,5M", "subtotal": "~$120M"},
        }
    },
    "Irã": {
        "total_estimado": "~$165M",
        "arsenal_restante_misseis_pct": 14,
        "arsenal_restante_drones_pct":  27,
        "armas": {
            "Míssil balístico": {"qty": 500,  "unit_cost": "$1,5M", "subtotal": "~$75M"},
            "Shahed-136":       {"qty": 2000, "unit_cost": "$35K",  "subtotal": "~$60M"},
            "Míssil cruzeiro":  {"qty": 60,   "unit_cost": "$500K", "subtotal": "~$30M"},
            "Foguetes proxy":   {"qty": 800,  "unit_cost": "$3K",   "subtotal": "~$2M"},
        }
    }
}

EXTRACT_PROMPT = """\
Você é um analista militar especializado em conflitos. Analise o texto abaixo sobre o conflito Irã/EUA/Israel (iniciado em 27 Fev 2026) e extraia APENAS números concretos sobre munições, armas e custos.

TEXTO DA FONTE:
{text}

DADOS ATUAIS (para referência e comparação):
{current}

RESPONDA APENAS COM JSON VÁLIDO — sem texto antes ou depois, sem markdown:
{{
  "updates": [
    {{
      "pais": "EUA|Israel|Irã",
      "arma": "nome exato da arma como está no JSON atual, ou novo nome se for nova arma",
      "campo": "qty|unit_cost|subtotal|total_estimado|arsenal_restante_misseis_pct|arsenal_restante_drones_pct",
      "valor_anterior": "valor que estava antes",
      "valor_novo": "valor extraído do texto",
      "confianca": "alta|media|baixa",
      "trecho_fonte": "trecho exato do texto que embasou essa extração (máx 80 chars)"
    }}
  ],
  "source_summary": "1 frase descrevendo a fonte e data do texto",
  "nenhum_numero_encontrado": false
}}

REGRAS:
- Só inclua updates com números EXPLÍCITOS no texto
- Se o texto mencionar "mais de 500 mísseis" → qty: 500, confianca: "media"
- Se mencionar percentual de arsenal destruído → campo: arsenal_restante_misseis_pct, valor: 100 - percentual_destruido
- Se não encontrar nenhum número relevante → retorne nenhum_numero_encontrado: true e updates: []
- NUNCA invente números — só extraia o que está no texto"""


# ─── Ollama ────────────────────────────────────────────────────────────────────

def call_ollama(prompt: str) -> dict | None:
    try:
        r = requests.post(
            OLLAMA_URL,
            json={
                "model":  OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.1, "num_predict": 800, "num_ctx": 3000},
            },
            timeout=300,
        )
        r.raise_for_status()
        raw = r.json().get("response", "").strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.MULTILINE).strip()
        return json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"  ✗ JSON inválido: {e}")
        return None
    except requests.RequestException as e:
        print(f"  ✗ Erro Ollama: {e}")
        return None


def check_ollama() -> bool:
    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=5)
        models = [m["name"] for m in r.json().get("models", [])]
        return any(OLLAMA_MODEL.split(":")[0] in m for m in models)
    except Exception:
        return False


# ─── Cache ─────────────────────────────────────────────────────────────────────

def load_arsenal() -> dict:
    if ARSENAL_PATH.exists():
        try:
            return json.loads(ARSENAL_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return DEFAULT_ARSENAL.copy()


def save_arsenal(data: dict):
    ARSENAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    ARSENAL_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


# ─── Aplicar updates no arsenal ───────────────────────────────────────────────

def apply_updates(arsenal: dict, updates: list[dict], source: str) -> tuple[dict, int]:
    changed = 0
    for upd in updates:
        pais   = upd.get("pais", "")
        arma   = upd.get("arma", "")
        campo  = upd.get("campo", "")
        valor  = upd.get("valor_novo")
        conf   = upd.get("confianca", "baixa")
        trecho = upd.get("trecho_fonte", "")

        if conf == "baixa":
            print(f"  ⚠️  Ignorado (confiança baixa): {pais} / {arma} / {campo} = {valor}")
            print(f"       Fonte: \"{trecho}\"")
            continue

        if pais not in arsenal:
            print(f"  ✗ País desconhecido: {pais}")
            continue

        # Campos de nível raiz do país (total_estimado, arsenal_restante_*)
        if campo in ("total_estimado", "arsenal_restante_misseis_pct", "arsenal_restante_drones_pct"):
            old = arsenal[pais].get(campo, "?")
            arsenal[pais][campo] = valor
            print(f"  ✅ {pais} → {campo}: {old} → {valor}  | \"{trecho}\"")
            changed += 1
            continue

        # Campos dentro de uma arma específica
        if "armas" not in arsenal[pais]:
            arsenal[pais]["armas"] = {}

        # Busca arma por nome (match parcial case-insensitive)
        matched_key = None
        for key in arsenal[pais]["armas"]:
            if arma.lower() in key.lower() or key.lower() in arma.lower():
                matched_key = key
                break

        if not matched_key:
            # Arma nova — adiciona ao arsenal
            arsenal[pais]["armas"][arma] = {campo: valor}
            print(f"  ✅ {pais} → NOVA ARMA '{arma}' → {campo}: {valor}  | \"{trecho}\"")
            changed += 1
            continue

        old = arsenal[pais]["armas"][matched_key].get(campo, "?")
        arsenal[pais]["armas"][matched_key][campo] = valor
        print(f"  ✅ {pais} / {matched_key} → {campo}: {old} → {valor}  | \"{trecho}\"")
        changed += 1

    if changed:
        arsenal["updated"] = datetime.now().strftime("%Y-%m-%d")
        arsenal["source"]  = source

    return arsenal, changed


# ─── Regenerar custos.html ────────────────────────────────────────────────────

def _fmt_qty(qty) -> str:
    """Formata quantidade: 5000 → '5.000', '~400' → '~400'"""
    if isinstance(qty, int):
        return f"{qty:,}".replace(",", ".")
    return str(qty)


def _bar_width(qty, max_qty: int = 5000) -> int:
    """Retorna % da barra (0-100)"""
    try:
        n = int(str(qty).replace("~", "").replace("+", "").replace(".", ""))
        return min(int(n / max_qty * 100), 100)
    except Exception:
        return 5


def regenerate_custos(arsenal: dict):
    """Lê o arsenal_data.json e regera as seções dinâmicas do custos.html."""
    if not CUSTOS_PATH.exists():
        print(f"  ✗ {CUSTOS_PATH} não encontrado")
        return

    html = CUSTOS_PATH.read_text(encoding="utf-8")
    updated = arsenal.get("updated", "?")
    source  = arsenal.get("source", "")

    # ── Atualiza cada card de país ─────────────────────────────────────────────
    for pais, cls in [("EUA", "us"), ("Israel", "il"), ("Irã", "ir")]:
        data  = arsenal.get(pais, {})
        total = data.get("total_estimado", "?")
        armas = data.get("armas", {})

        # Atualiza total no header do card
        html = re.sub(
            rf'(class="country-card {cls}".*?class="cc-total-num">)[^<]+',
            rf'\g<1>{total}',
            html, flags=re.DOTALL, count=1
        )

        # Reconstrói linhas de armas do card
        rows_html = ""
        for nome, vals in armas.items():
            qty      = _fmt_qty(vals.get("qty", "?"))
            ucost    = vals.get("unit_cost", "?")
            subtotal = vals.get("subtotal", "")
            rows_html += f"""        <div class="cc-weapon-row">
          <div class="cc-weapon-name">{nome}</div>
          <div class="cc-weapon-unit">{ucost}/un</div>
          <div class="cc-weapon-qty {cls}">{qty}</div>
          <div class="cc-weapon-subtotal">subtotal estimado: {subtotal}</div>
        </div>\n"""

        # Substitui o bloco cc-weapons do país
        html = re.sub(
            rf'(class="country-card {cls}".*?<div class="cc-weapons">).*?(</div>\s*</div>\s*<!-- {"Israel" if cls=="il" else "IRÃ" if cls=="ir" else "ISRAEL"})',
            lambda m: m.group(1) + "\n" + rows_html + "      " + m.group(2),
            html, flags=re.DOTALL, count=1
        )

    # ── Atualiza barras do gráfico para Irã (arsenal restante) ────────────────
    ir_data     = arsenal.get("Irã", {})
    miss_pct    = ir_data.get("arsenal_restante_misseis_pct", 14)
    drones_pct  = ir_data.get("arsenal_restante_drones_pct", 27)

    # Atualiza qtd de drones e mísseis nas barras
    ir_armas    = ir_data.get("armas", {})
    shahed_qty  = ir_armas.get("Shahed-136", {}).get("qty", 2000)
    missil_qty  = ir_armas.get("Míssil balístico", {}).get("qty", 500)

    bar_shahed  = _bar_width(shahed_qty)
    bar_missil  = _bar_width(missil_qty)

    # Atualiza barra de drones
    html = re.sub(
        r'(Drones Kamikaze.*?bar-fill ir" style="width:)\d+%">[\d\.~]+',
        rf'\g<1>{bar_shahed}%">{_fmt_qty(shahed_qty)}',
        html, flags=re.DOTALL, count=1
    )
    # Atualiza barra de mísseis balísticos do Irã
    html = re.sub(
        r'(Mísseis Balísticos.*?IRÃ.*?bar-fill ir" style="width:)\d+%">[\d\.~]+',
        rf'\g<1>{bar_missil}%">{_fmt_qty(missil_qty)}',
        html, flags=re.DOTALL, count=1
    )

    # ── Atualiza disclaimer de data ────────────────────────────────────────────
    hoje = datetime.now().strftime("%d %b %Y").lstrip("0")
    html = re.sub(r'(com dados até )\d+ \w+ \d{4}', rf'\g<1>{hoje}', html)

    # ── Adiciona badge de última atualização do arsenal ───────────────────────
    badge = f'<span class="update-badge">arsenal · {updated}</span>'
    html  = re.sub(
        r'(<h2>Gasto Estimado por País</h2>)',
        rf'\1\n  <p style="font-size:0.75rem;color:var(--muted);margin-bottom:1rem;">'
        rf'Última atualização dos dados: <strong style="color:var(--text)">{updated}</strong> '
        rf'— {source}</p>',
        html, count=1
    )
    # Remove badge duplicado se já existir
    html = re.sub(
        r'<p style="font-size:0\.75rem.*?</p>\n  <p style="font-size:0\.75rem',
        '<p style="font-size:0.75rem',
        html, flags=re.DOTALL
    )

    CUSTOS_PATH.write_text(html, encoding="utf-8")
    print(f"  ✅ custos.html atualizado — dados de {updated}")


# ─── Input do usuário ─────────────────────────────────────────────────────────

def get_text_input() -> str:
    print("\n" + "═" * 60)
    print("  Arsenal Update — Conflito Irã 2026")
    print("═" * 60)
    print("\nCole o texto da fonte abaixo.")
    print("Pressione Enter duas vezes quando terminar.\n")
    print("Fontes recomendadas:")
    print("  → ISW:     understandingwar.org")
    print("  → CENTCOM: centcom.mil/MEDIA/PRESS-RELEASES")
    print("  → IDF:     idf.il/en")
    print("─" * 60 + "\n")

    lines = []
    empty_count = 0
    while True:
        try:
            line = input()
            if line == "":
                empty_count += 1
                if empty_count >= 2:
                    break
            else:
                empty_count = 0
                lines.append(line)
        except EOFError:
            break

    return "\n".join(lines).strip()


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    # Verifica Ollama
    if not check_ollama():
        print("❌ Ollama não está rodando.")
        print("   Execute: ollama serve")
        sys.exit(1)

    print(f"✅ Ollama disponível ({OLLAMA_MODEL})")

    # Carrega arsenal atual
    arsenal = load_arsenal()
    print(f"📂 Arsenal carregado — última atualização: {arsenal.get('updated', '?')}")

    # Mostra resumo atual
    print("\nResumo atual:")
    for pais in ["EUA", "Israel", "Irã"]:
        data  = arsenal.get(pais, {})
        total = data.get("total_estimado", "?")
        n     = len(data.get("armas", {}))
        print(f"  {pais:8} → {total:10} | {n} armas cadastradas")

    # Input do texto
    texto = get_text_input()

    if not texto:
        print("\n⚠️  Nenhum texto fornecido. Saindo.")
        sys.exit(0)

    print(f"\n📝 Texto recebido: {len(texto)} caracteres")
    print("🤖 Extraindo números com Ollama...")

    # Chama Ollama
    prompt = EXTRACT_PROMPT.format(
        text    = texto[:3000],  # limita pra não estourar contexto
        current = json.dumps({
            p: {
                "total_estimado": arsenal.get(p, {}).get("total_estimado"),
                "armas": list(arsenal.get(p, {}).get("armas", {}).keys())
            }
            for p in ["EUA", "Israel", "Irã"]
        }, ensure_ascii=False)
    )

    result = call_ollama(prompt)

    if not result:
        print("❌ Ollama não retornou resultado. Tente novamente.")
        sys.exit(1)

    if result.get("nenhum_numero_encontrado"):
        print("\n⚠️  Nenhum número relevante encontrado no texto.")
        print("   Tente um texto mais específico com dados de munições.")
        sys.exit(0)

    updates = result.get("updates", [])
    source  = result.get("source_summary", f"Atualização manual {datetime.now().strftime('%Y-%m-%d')}")

    print(f"\n🔍 {len(updates)} possível(is) atualização(ões) encontrada(s):")
    print(f"   Fonte: {source}\n")

    if not updates:
        print("⚠️  Nenhuma atualização encontrada.")
        sys.exit(0)

    # Mostra preview e pede confirmação
    print("─" * 60)
    for upd in updates:
        conf_icon = "✅" if upd.get("confianca") == "alta" else "⚠️ " if upd.get("confianca") == "media" else "❌"
        print(f"  {conf_icon} [{upd.get('confianca','?'):5}] {upd.get('pais','?'):8} / "
              f"{upd.get('arma','?'):20} / {upd.get('campo','?'):10} → {upd.get('valor_novo','?')}")
        if upd.get("trecho_fonte"):
            print(f"            \"{upd['trecho_fonte']}\"")
    print("─" * 60)

    resposta = input("\nAplicar essas atualizações? [S/n] ").strip().lower()
    if resposta in ("n", "nao", "não"):
        print("Cancelado.")
        sys.exit(0)

    # Aplica e salva
    print("\nAplicando...")
    arsenal, changed = apply_updates(arsenal, updates, source)

    if changed:
        save_arsenal(arsenal)
        print(f"\n💾 arsenal_data.json salvo — {changed} campo(s) atualizado(s)")

        print("🔄 Regenerando custos.html...")
        regenerate_custos(arsenal)

        print(f"\n✅ Tudo pronto! Rode 'git add pages/custos.html && git push' para publicar.")
    else:
        print("\n⚠️  Nenhuma alteração aplicada (todos com confiança baixa?).")


if __name__ == "__main__":
    main()
