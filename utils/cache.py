"""Gerenciamento de cache JSON para artigos brutos e processados."""
import json
from pathlib import Path
from datetime import datetime

from topics import TOPIC as T

CACHE_DIR          = Path(T.CACHE_DIR)          # cada tema tem o seu cache
RAW_CACHE          = CACHE_DIR / "raw_articles.json"
RAW_CACHE_MAX      = 1500   # artigos brutos guardados (os mais recentes); o resto já foi processado
PROCESSED_CACHE    = CACHE_DIR / "processed_articles.json"
PIPELINE_STATE     = CACHE_DIR / "pipeline_state.json"
HISTORY_CACHE      = CACHE_DIR / "history.json"  # notícias acumuladas por seção (HISTORY_LIMIT)


def _read(path: Path) -> dict | list:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {} if path.suffix == ".json" and "state" in path.name else []


def _write(path: Path, data):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ── Pipeline state (last_run, seen_urls, newest_article_date) ─────────────────

def load_state() -> dict:
    return _read(PIPELINE_STATE)


def save_state(state: dict):
    _write(PIPELINE_STATE, {**state, "updated_at": datetime.now().isoformat()})


def mark_urls_seen(new_articles: list[dict], state: dict) -> dict:
    """Adiciona URLs ao set de vistas. Limita a 5000 entradas."""
    # Mantém a ORDEM (antigas → novas) para que o corte descarte as mais antigas.
    # (Antes usava set(), e o corte em 5000 jogava fora URLs aleatórias.)
    ordered = list(state.get("seen_urls", [])) + [a["url"] for a in new_articles if a.get("url")]
    merged  = list(dict.fromkeys(ordered))[-5000:]
    return {**state, "seen_urls": merged, "total_seen": len(merged)}


def filter_unseen(articles: list[dict], state: dict) -> list[dict]:
    """Remove artigos já processados anteriormente."""
    seen = set(state.get("seen_urls", []))
    fresh = [a for a in articles if a.get("url") not in seen]
    dupes = len(articles) - len(fresh)
    if dupes:
        print(f"  ♻️  {dupes} artigo(s) ignorados (já processados)")
    return fresh


# ── Raw articles (saída do scraper) ───────────────────────────────────────────

def load_raw() -> list[dict]:
    return _read(RAW_CACHE)


def save_raw(articles: list[dict], accumulate: bool = True):
    """Salva artigos brutos. Por padrão acumula com os existentes (dedup por URL)."""
    if accumulate:
        existing = _read(RAW_CACHE) or []
        existing_urls = {a.get("url") for a in existing}
        new_only = [a for a in articles if a.get("url") not in existing_urls]
        combined = (existing + new_only)[-RAW_CACHE_MAX:]
        _write(RAW_CACHE, combined)
        print(f"  💾 +{len(new_only)} novos ({len(combined)} total) → {RAW_CACHE}")
    else:
        _write(RAW_CACHE, articles)
        print(f"  💾 {len(articles)} artigos brutos salvos → {RAW_CACHE}")


# ── Processed articles (saída do processor) ───────────────────────────────────

def load_processed() -> dict:
    data = _read(PROCESSED_CACHE)
    return data if isinstance(data, dict) else {}


def save_processed(summaries: dict):
    _write(PROCESSED_CACHE, summaries)
    total_events = sum(
        len(v.get("new_events", [])) for v in summaries.values() if isinstance(v, dict)
    )
    print(f"  💾 {total_events} eventos processados salvos → {PROCESSED_CACHE}")


# ── Histórico por seção (temas com HISTORY_LIMIT > 0) ─────────────────────────

def load_history() -> dict:
    data = _read(HISTORY_CACHE)
    return data if isinstance(data, dict) else {}


def save_history(history: dict):
    _write(HISTORY_CACHE, history)
