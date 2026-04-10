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

    body   = (event.get("body")   or "")[:300]
    detail = (event.get("detail") or event.get("full_text") or body)[:1200]
    return f"""    <div class="tl-item">
      <input class="detail-toggle" type="checkbox" id="ev_{idx}">
      <label class="expand-btn" for="ev_{idx}">↳ expandir</label>
      <div class="expandable-body">{detail}</div>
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

    html = page_path.read_text(encoding="utf-8")

    # ── Timeline: injeta cards direto no topo da #main-timeline ───────────────
    if section == "timeline" and 'id="main-timeline"' in html:
        html = re.sub(
            r"<!-- AUTO-UPDATE:timeline-cards -->.*?<!-- END-AUTO-UPDATE:timeline-cards -->",
            "", html, flags=re.DOTALL,
        )
        new_cards = (
            f"<!-- AUTO-UPDATE:timeline-cards | {now_str} -->\n"
            f"{cards_html}\n"
            f"<!-- END-AUTO-UPDATE:timeline-cards -->"
        )
        if "<!-- TIMELINE-INSERT -->" in html:
            html = html.replace("<!-- TIMELINE-INSERT -->",
                                f"<!-- TIMELINE-INSERT -->\n{new_cards}")
        else:
            html = html.replace('id="main-timeline">',
                                f'id="main-timeline">\n{new_cards}', 1)
        html = re.sub(r'(Situação em atualização · )[^\<"]+',
                      rf'\g<1>{datetime.now().strftime("%d %b %Y")}', html)
        page_path.write_text(html, encoding="utf-8")
        print(f"  ✅ timeline.html atualizado — {len(events_sorted)} evento(s) no topo")
        return True

    # ── Outras páginas: bloco de seção separado ───────────────────────────────
    n_arts   = summary.get("_total_articles", len(events))
    new_block = f"""<!-- AUTO-UPDATE:{section} | {now_str} -->
<div class="section" id="latest-{section}">
  <div class="section-label">// Últimas Notícias</div>
  <h2>Atualizações Recentes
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

    # Remove bloco anterior se existir
    html = re.sub(
        rf"<!-- AUTO-UPDATE:{section}.*?<!-- END-AUTO-UPDATE:{section} -->",
        "", html, flags=re.DOTALL,
    )

    # Injeta após o marcador estático <!-- INSERT:{section} -->
    marker = f"<!-- INSERT:{section} -->"
    if marker in html:
        html = html.replace(marker, new_block + f"\n{marker}")
    else:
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
    """Injeta todos os resumos. Alvos usa lógica especial por atacante/categoria."""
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


# ── ALVOS PAGE SPECIAL INJECTION ──────────────────────────────────────────────

ATACANTE_CAT_ID = {
    "EUA":       "us",
    "Israel":    "il",
    "Irã":       "ir",
    "Hezbollah": "hzb",
}

CAT_ID = {
    "militar":        "militar",
    "nuclear":        "nuclear",
    "infraestrutura": "infra",
    "civil":          "civil",
}


def _build_target_item(target: dict) -> str:
    src_html = ""
    if target.get("url"):
        src_html = f'<a href="{target["url"]}" target="_blank" rel="noopener">↗ {target.get("source","fonte")}</a>'
    return (
        f'<div class="target-item new">'
        f'<div class="target-item-name">{target.get("nome","")}</div>'
        f'<div class="target-item-meta">{target.get("descricao","")}</div>'
        f'<div class="target-item-date">{target.get("date","")} {src_html}</div>'
        f'</div>'
    )


def inject_alvos(summary: dict, page_path: Path) -> bool:
    """
    Injeta novos alvos diretamente nas categorias corretas do alvos.html.
    Também atualiza os contadores e os textos de summary por atacante.
    """
    if not page_path.exists():
        print(f"  ⚠️  alvos.html não encontrado: {page_path}")
        return False

    html = page_path.read_text(encoding="utf-8")
    changed = False

    # ── Injeta novos alvos nas categorias ─────────────────────────────────────
    for target in summary.get("new_targets", []):
        atk = target.get("atacante", "")
        cat = target.get("categoria", "")
        atk_id = ATACANTE_CAT_ID.get(atk)
        cat_id = CAT_ID.get(cat)

        if not atk_id or not cat_id:
            continue

        container_id = f'id="cat-{atk_id}-{cat_id}"'
        if container_id not in html:
            continue

        # Insere o novo item antes do primeiro </div> de fechamento da categoria
        new_item = _build_target_item(target)
        # Acha o container e injeta depois do cat-header
        pattern = rf'(<div class="target-category" {re.escape(container_id)}>.*?</div>)'
        cat_header_end = f'id="cat-{atk_id}-{cat_id}">'
        insert_after = f'</div>\n        '  # fecha cat-header

        # Estratégia simples: injeta após o bloco cat-header
        cat_block_start = html.find(f'id="cat-{atk_id}-{cat_id}"')
        if cat_block_start == -1:
            continue

        # Acha o fim do cat-header dentro desse bloco
        header_end = html.find('</div>', cat_block_start)
        if header_end == -1:
            continue
        header_end += len('</div>')

        # Remove .cat-empty se existir (categoria deixa de estar vazia)
        html = re.sub(
            rf'(<div class="target-category" id="cat-{atk_id}-{cat_id}">.*?)<div class="cat-empty">.*?</div>',
            r'\1',
            html, flags=re.DOTALL, count=1
        )

        # Injeta o novo item
        insert_pos = html.find('</div>', html.find(f'id="cat-{atk_id}-{cat_id}"'))
        insert_pos += len('</div>')
        html = html[:insert_pos] + '\n        ' + new_item + html[insert_pos:]

        # Atualiza o contador da categoria
        count_id = f'cat-{atk_id}-{cat_id}'
        cat_items = len(re.findall(r'class="target-item', html[html.find(f'id="{count_id}"'):html.find(f'id="cat-{atk_id}-', html.find(f'id="{count_id}"') + 1)]))
        html = re.sub(
            rf'(id="{count_id}"[^>]*>.*?<span class="cat-count">)\d+',
            rf'\g<1>{max(cat_items, 1)}',
            html, flags=re.DOTALL, count=1
        )
        changed = True

    # ── Atualiza stats ─────────────────────────────────────────────────────────
    for upd in summary.get("stat_updates", []):
        stat_id   = upd.get("stat_id", "")
        new_val   = upd.get("novo_valor", "")
        if stat_id and new_val:
            html, n = re.subn(
                rf'(<div class="att-stat-num" id="{stat_id}">)[^<]+',
                rf'\g<1>{new_val}',
                html, count=1
            )
            if n:
                changed = True

    # ── Atualiza focus-summary ─────────────────────────────────────────────────
    for upd in summary.get("summary_updates", []):
        atk    = upd.get("atacante", "")
        text   = upd.get("summary", "")
        atk_id = ATACANTE_CAT_ID.get(atk)
        if atk_id and text:
            html, n = re.subn(
                rf'(id="alvos-{atk_id}".*?<div class="focus-summary"[^>]*>)[^<]+',
                rf'\g<1>{text}',
                html, flags=re.DOTALL, count=1
            )
            if n:
                changed = True

    if changed:
        page_path.write_text(html, encoding="utf-8")
        n_targets = len(summary.get("new_targets", []))
        print(f"  ✅ alvos.html atualizado — {n_targets} novo(s) alvo(s)")
    else:
        print(f"  ℹ️  alvos.html — sem alterações")

    return True
