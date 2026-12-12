"""Utilitários de data para o pipeline."""
from datetime import datetime, timedelta

from topics import TOPIC as T

# Data inicial do tema (nome antigo mantido por compatibilidade)
CONFLICT_START_DATE = T.START_DATE

MONTH_PT = {
    "Jan": "Jan", "Feb": "Fev", "Mar": "Mar", "Apr": "Abr",
    "May": "Mai", "Jun": "Jun", "Jul": "Jul", "Aug": "Ago",
    "Sep": "Set", "Oct": "Out", "Nov": "Nov", "Dec": "Dez",
}


def get_from_date(cache: dict) -> str:
    """
    Retorna YYYY-MM-DD para usar como `from` na NewsAPI.
    NewsAPI free só aceita YYYY-MM-DD — nunca mandar HH:MM:SS.

    Lógica:
    - Primeiro run → CONFLICT_START_DATE
    - Runs seguintes → data do artigo mais recente visto - 1 dia
    """
    newest = cache.get("newest_article_date")
    last   = cache.get("last_run")

    if newest:
        try:
            dt = datetime.strptime(newest, "%Y-%m-%d") - timedelta(days=1)
            reason = f"artigo mais recente ({newest}) - 1 dia"
        except ValueError:
            dt = None; reason = None
    elif last:
        try:
            dt = datetime.fromisoformat(last) - timedelta(days=1)
            reason = f"último run ({last[:10]}) - 1 dia"
        except ValueError:
            dt = None; reason = None
    else:
        dt = None; reason = None

    conflict_start  = datetime.strptime(CONFLICT_START_DATE, "%Y-%m-%d")
    oldest_allowed  = datetime.now() - timedelta(days=29)   # limite NewsAPI free
    if dt is None:
        dt, reason = conflict_start, "primeiro run"
    dt = max(dt, conflict_start, oldest_allowed)

    result = dt.strftime("%Y-%m-%d")
    print(f"  📅 Buscando desde: {result}  ({reason})")
    return result


def format_date_pt(iso_date: str) -> str:
    """'2026-03-07T...' → '7 Mar'"""
    try:
        dt = datetime.fromisoformat(iso_date.replace("Z", "+00:00"))
        s  = dt.strftime("%-d %b")
        for en, pt in MONTH_PT.items():
            s = s.replace(en, pt)
        return s
    except Exception:
        return iso_date[:10]


def strftime_pt(dt: datetime, fmt: str) -> str:
    """strftime com o mês abreviado em português ('9 Dec 2026' → '9 Dez 2026')."""
    s = dt.strftime(fmt)
    for en, pt in MONTH_PT.items():
        s = s.replace(en, pt)
    return s


def newest_date_from_articles(articles: list[dict], fallback: str) -> str:
    """Retorna a data mais recente de uma lista de artigos (YYYY-MM-DD)."""
    dates = []
    for a in articles:
        pub = a.get("published_at", "")
        if pub:
            try:
                dates.append(datetime.fromisoformat(pub.replace("Z", "+00:00")))
            except ValueError:
                pass
    return max(dates).strftime("%Y-%m-%d") if dates else fallback
