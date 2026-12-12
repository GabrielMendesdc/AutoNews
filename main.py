#!/usr/bin/env python3
"""
AutoNews — Pipeline de notícias por tema
========================================

TEMAS (topics/<tema>.py):
    iran   Conflito Irã/EUA/Israel 2026  → pages/      (padrão)
    ia     Radar de IA (Claude & cia.)   → pages/ia/

USO:
    python main.py                    # roda tudo (scrape + treat + inject) no tema padrão
    python main.py --topic ia         # qualquer comando abaixo vale para outro tema
    python main.py --only-scrape      # só busca notícias e salva raw_articles.json
    python main.py --only-treat       # só processa o raw_articles.json já salvo (sem gastar NewsAPI)
    python main.py --only-inject      # só injeta o processed_articles.json já salvo no HTML
    python main.py --force-processor ollama   # força uso do Ollama mesmo sem checar disponibilidade
    python main.py --force-processor gemini   # força uso do Gemini
    python main.py --force-processor local    # força fallback local sem IA
    python main.py --reset-cache              # apaga cache de URLs vistas (para rebuscar tudo)
    python main.py --status                   # mostra estado atual do cache

REQUISITOS:
    pip install requests python-dotenv beautifulsoup4

PARA IA LOCAL (recomendado):
    1. Instale Ollama: https://ollama.com/download
    2. ollama pull qwen2.5:7b
    3. ollama serve   (deixe rodando)

PARA GEMINI (fallback online gratuito):
    Adicione GEMINI_API_KEY no .env
    Key em: https://aistudio.google.com/app/apikey
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Garante que os imports funcionam com a estrutura de pastas
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv()

# O tema precisa estar definido ANTES de importar o resto do pipeline,
# porque scraper/processadores/injetor leem as constantes dele no import.
_pre = argparse.ArgumentParser(add_help=False)
_pre.add_argument("--topic", default=os.getenv("AUTONEWS_TOPIC", "iran"))
os.environ["AUTONEWS_TOPIC"] = _pre.parse_known_args()[0].topic

from topics               import TOPIC, available as available_topics

from scraper.newsapi      import fetch_all
from processor            import process as ai_process
from utils.cache          import (load_state, save_state, load_raw, save_raw,
                                   load_processed, save_processed,
                                   mark_urls_seen, filter_unseen)
from utils.date_utils     import get_from_date, newest_date_from_articles, CONFLICT_START_DATE, strftime_pt
from utils.html_injector  import inject_all


# ─── CLI ──────────────────────────────────────────────────────────────────────

def parse_args():
    p = argparse.ArgumentParser(
        description="AutoNews — pipeline de atualização por tema",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--topic", choices=available_topics(), default=os.environ["AUTONEWS_TOPIC"],
                   help="Tema a atualizar (default: iran)")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--only-scrape",  action="store_true",
                      help="Só busca notícias e salva raw_articles.json")
    mode.add_argument("--only-treat",   action="store_true",
                      help="Só processa raw_articles.json já salvo (não gasta NewsAPI)")
    mode.add_argument("--only-inject",  action="store_true",
                      help="Só injeta processed_articles.json no HTML")
    mode.add_argument("--reset-cache",  action="store_true",
                      help="Apaga cache de URLs vistas (rebusca tudo)")
    mode.add_argument("--status",       action="store_true",
                      help="Mostra estado atual do cache e sai")

    p.add_argument("--force-processor", choices=["auto", "ollama", "gemini", "local"],
                   default="auto",
                   help="Força uso de um processador específico (default: auto)")
    p.add_argument("--no-enrich", action="store_true",
                   help="Pula o scraping de texto completo (mais rápido)")
    return p.parse_args()


# ─── HELPERS ──────────────────────────────────────────────────────────────────

def print_header():
    print("\n" + "═" * 58)
    print(f"  🌐 AutoNews — {TOPIC.NAME}")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("═" * 58)


def print_report(raw: list, processed: dict):
    print("\n" + "─" * 58)
    print("  RELATÓRIO FINAL")
    print("─" * 58)
    by_cat = {}
    for a in raw:
        by_cat.setdefault(a.get("category", "?"), []).append(a)

    for cat, arts in by_cat.items():
        summ    = processed.get(cat, {})
        n_ev    = len(summ.get("new_events", [])) if isinstance(summ, dict) else 0
        print(f"  [{cat:12}] {len(arts):2} artigos → {n_ev} evento(s) gerado(s)")

    total_events = sum(
        len(v.get("new_events", [])) for v in processed.values() if isinstance(v, dict)
    )
    print("─" * 58)
    print(f"  Total artigos processados : {len(raw)}")
    print(f"  Total eventos no HTML     : {total_events}")
    print(f"  Cache raw                 : cache/raw_articles.json")
    print(f"  Cache processed           : cache/processed_articles.json")
    print("═" * 58 + "\n")


def show_status():
    state = load_state()
    raw   = load_raw()
    proc  = load_processed()

    print("\n📊 Status do Pipeline")
    print("─" * 40)
    print(f"  Último run        : {state.get('last_run', 'nunca')[:19]}")
    print(f"  Artigo mais novo  : {state.get('newest_article_date', 'n/a')}")
    print(f"  URLs já vistas    : {state.get('total_seen', 0)}")
    print(f"  Raw articles      : {len(raw)} artigos em cache")
    total_ev = sum(len(v.get("new_events", [])) for v in proc.values() if isinstance(v, dict))
    print(f"  Eventos processados: {total_ev}")
    print("─" * 40 + "\n")


# ─── MODOS ────────────────────────────────────────────────────────────────────

def run_scrape(state: dict, enrich: bool = True) -> list[dict]:
    """Etapa 1: busca notícias e salva raw_articles.json."""
    print("\n📡 ETAPA 1 — Scraping NewsAPI")
    print("─" * 40)

    from_date = get_from_date(state)
    seen_urls = set(state.get("seen_urls", []))
    articles  = fetch_all(from_date, enrich=enrich, seen_urls=seen_urls)

    if not articles:
        print("  ⚠️  Nenhum artigo encontrado. Verifique a NEWSAPI_KEY.")
        return []

    # Filtra só os novos (não vistos antes)
    fresh = filter_unseen(articles, state)
    if not fresh:
        print("  ✅ Sem artigos novos desde o último run.")
        return []

    save_raw(fresh)

    # Atualiza disclaimer em todas as páginas com a data de hoje
    try:
        import re as _re
        hoje = strftime_pt(datetime.now(), "%d %b %Y").lstrip("0")
        pages_dir = Path(TOPIC.PAGES_DIR)
        if pages_dir.exists():
            for page in pages_dir.glob("*.html"):
                html = page.read_text(encoding="utf-8")
                novo = _re.sub(r'(com dados até )\d+ \w+ \d{4}', rf'\g<1>{hoje}', html)
                if novo != html:
                    page.write_text(novo, encoding="utf-8")
            print(f"  📅 Disclaimer atualizado para {hoje}")
    except Exception as e:
        print(f"  ⚠️  Erro ao atualizar disclaimer: {e}")

    return fresh


def run_treat(articles: list[dict], force_processor: str = "auto") -> dict:
    """Etapa 2: processa artigos com IA e salva processed_articles.json."""
    print("\n🧠 ETAPA 2 — Processamento com IA")
    print("─" * 40)

    if not articles:
        articles = load_raw()
        if not articles:
            print("  ❌ Nenhum artigo em cache. Rode --only-scrape primeiro.")
            return {}
        print(f"  📂 Carregados {len(articles)} artigos do cache raw")

    # Agrupa por categoria
    by_category: dict[str, list] = {}
    for art in articles:
        by_category.setdefault(art.get("category", "timeline"), []).append(art)

    summaries = ai_process(by_category, force=force_processor)

    if summaries:
        save_processed(summaries)
    else:
        print("  ⚠️  Nenhum resumo gerado.")

    return summaries


def run_inject(summaries: dict):
    """Etapa 3: injeta eventos nas páginas HTML."""
    print("\n✏️  ETAPA 3 — Injeção no HTML")
    print("─" * 40)

    if not summaries:
        summaries = load_processed()
        if not summaries:
            print("  ❌ Nenhum dado processado. Rode --only-treat primeiro.")
            return
        print(f"  📂 Carregados dados do cache processed")

    inject_all(summaries)


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    args = parse_args()
    print_header()

    # ── --status ──────────────────────────────────────────────────────────────
    if args.status:
        show_status()
        return

    # ── --reset-cache ─────────────────────────────────────────────────────────
    if args.reset_cache:
        from utils.cache import PIPELINE_STATE
        if PIPELINE_STATE.exists():
            PIPELINE_STATE.unlink()
            print(f"  🗑️  Cache de state apagado. Próximo run rebusca tudo desde {CONFLICT_START_DATE}.")
        else:
            print("  ℹ️  Cache já estava vazio.")
        return

    state = load_state()
    enrich = not args.no_enrich

    # ── --only-scrape ─────────────────────────────────────────────────────────
    if args.only_scrape:
        articles = run_scrape(state, enrich=enrich)
        if articles:
            newest = newest_date_from_articles(articles, CONFLICT_START_DATE)
            state  = mark_urls_seen(articles, {
                **state,
                "last_run":            datetime.now().isoformat(),
                "newest_article_date": newest,
            })
            save_state(state)
            print(f"\n  ✅ {len(articles)} artigos salvos. Rode --only-treat para processar.")
        return

    # ── --only-treat ──────────────────────────────────────────────────────────
    if args.only_treat:
        summaries = run_treat([], force_processor=args.force_processor)
        if summaries:
            print(f"\n  ✅ Processado. Rode --only-inject para atualizar o HTML.")
        return

    # ── --only-inject ─────────────────────────────────────────────────────────
    if args.only_inject:
        run_inject({})
        return

    # ── MODO COMPLETO (default) ───────────────────────────────────────────────
    articles  = run_scrape(state, enrich=enrich)

    # Sem artigos novos: NÃO reprocessa o cache antigo nem reinjeta no HTML.
    # (Antes, run_treat([]) carregava todo o raw_articles.json e republicava
    #  notícias velhas como "Atualizações Recentes" com a data de hoje.)
    if not articles:
        print("\n  ℹ️  Nada novo — páginas HTML mantidas como estão.")
        return

    summaries = run_treat(articles, force_processor=args.force_processor)
    run_inject(summaries)

    # Salva state final
    if articles:
        newest = newest_date_from_articles(articles, CONFLICT_START_DATE)
        state  = mark_urls_seen(articles, {
            **state,
            "last_run":            datetime.now().isoformat(),
            "newest_article_date": newest,
            "last_batch":          len(articles),
        })
        save_state(state)

    print_report(articles, summaries)


if __name__ == "__main__":
    main()
