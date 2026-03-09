"""
Injeta eventos processados nas páginas HTML estáticas.
Cada página tem um marcador <!-- AUTO-UPDATE:nome_secao --> onde o bloco é injetado.
"""
import re
from pathlib import Path
from datetime import datetime, timezone

PAGES_DIR = Path(__file__).parent.parent / "pages"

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

# Mapa: nome_secao → arquivo HTML
SECTION_PAGE_MAP = {
    "timeline":   "timeline.html",
    "custos":     "custos.html",
    "aliados":    "aliados.html",
    "alvos":      "alvos.html",
    "vitimas":    "vitimas.html",
    "estrategia": "estrategia.html",
    "incursoes":  "incursoes.html",
}


def _tags_html(tags: list[str]) -> str:
    return "".join(
        f'<span class="tag {TAG_CLASS_MAP.get(t, "tag-neutral")}">{t}</span>'
        for t in (tags or [])
    )


def _build_tl_card(event: dict, idx: int) -> str:
    tags_html   = _tags_html(event.get("tags", []))
    source_html = ""
    if event.get("url"):
        src = event.get("source", "fonte")
        source_html = f'<a class="source-link" href="{event["url"]}" target="_blank" rel="noopener">↗ {src}</a>'

    body = (event.get("body") or "")[:300]
    return f"""    <div class="tl-item">
      <input class="detail-toggle" type="checkbox" id="ev_{idx}">
      <label class="expand-btn" for="ev_{idx}">↳ expandir</label>
      <div class="expandable-body">{body}<br>{source_html}</div>
      <div class="tl-card">
        <div class="tl-date">{event.get("date","")}</div>
        <div class="tl-title">{event.get("title","")}</div>
        <div class="tl-body">{body[:180]}</div>
        <div class="tl-tags">{tags_html}</div>
      </div>
    </div>"""


def inject_into_page(section: str, summary: dict, now_str: str, base_idx: int = 0) -> bool:
    """
    Injeta os eventos de `summary` no HTML da página correspondente.
    Procura o marcador <!-- AUTO-UPDATE:section --> e substitui o bloco.
    """
    page_file = SECTION_PAGE_MAP.get(section)
    if not page_file:
        return False

    page_path = PAGES_DIR / page_file
    if not page_path.exists():
        print(f"  ⚠️  Página não encontrada: {page_path}")
        return False

    events = summary.get("new_events", [])
    if not events:
        return True

    # Ordena mais recente primeiro
    events_sorted = sorted(
        events,
        key=lambda e: e.get("date", ""),
        reverse=True
    )

    cards_html = "\n".join(
        _build_tl_card(ev, base_idx + i) for i, ev in enumerate(events_sorted[:10])
    )

    n_arts   = summary.get("_total_articles", len(events))
    new_block = f"""<!-- AUTO-UPDATE:{section} | {now_str} -->
<div class="section" id="latest-{section}">
  <div class="section-label">// Últimas Notícias</div>
  <h2>📰 Atualizações Recentes
    <span class="update-badge">{n_arts} artigos · {now_str}</span>
  </h2>
  <p style="font-size:0.82rem;color:var(--muted);margin-bottom:1.5rem;">
    Detectadas automaticamente. Clique para expandir e ver fonte.
  </p>
  <div class="timeline">
{cards_html}
  </div>
</div>
<!-- END-AUTO-UPDATE:{section} -->"""

    html = page_path.read_text(encoding="utf-8")

    # Remove bloco anterior se existir
    html = re.sub(
        rf"<!-- AUTO-UPDATE:{section}.*?<!-- END-AUTO-UPDATE:{section} -->",
        "",
        html,
        flags=re.DOTALL,
    )

    # Injeta após o marcador estático <!-- INSERT:{section} -->
    marker = f"<!-- INSERT:{section} -->"
    if marker in html:
        html = html.replace(marker, new_block + f"\n{marker}")
    else:
        # Fallback: injeta antes do primeiro <div class="section"
        html = html.replace(
            '<div class="section"',
            new_block + '\n<div class="section"',
            1,
        )

    # Atualiza timestamp no header da página
    html = re.sub(
        r'(Situação em atualização · )[^\<"]+',
        rf'\g<1>{datetime.now().strftime("%d %b %Y")}',
        html,
    )

    page_path.write_text(html, encoding="utf-8")
    print(f"  ✅ {page_file} atualizado — {len(events_sorted)} evento(s)")
    return True


def inject_all(summaries: dict):
    """Injeta todos os resumos nas páginas correspondentes."""
    now_str = datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC")
    base_idx = 0
    updated = 0
    for section, summary in summaries.items():
        if isinstance(summary, dict) and summary.get("new_events"):
            ok = inject_into_page(section, summary, now_str, base_idx)
            if ok:
                updated += 1
                base_idx += len(summary.get("new_events", []))
    print(f"\n  📄 {updated} página(s) HTML atualizada(s)")
