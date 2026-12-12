"""
Injeta eventos processados nas páginas HTML estáticas.
Cada página tem um marcador <!-- AUTO-UPDATE:nome_secao --> onde o bloco é injetado.
"""
import re
import html as html_lib
from pathlib import Path
from datetime import datetime, timezone

from utils.date_utils import strftime_pt
from utils.cache import load_history, save_history
from topics import TOPIC as T

# Páginas, seções e cores das tags vêm do tema ativo (topics/<tema>.py)
PAGES_DIR        = Path(T.PAGES_DIR)
TAG_CLASS_MAP    = T.TAG_CLASS_MAP
SECTION_PAGE_MAP = T.SECTION_PAGE_MAP          # nome_secao → arquivo HTML
HISTORY_LIMIT    = getattr(T, "HISTORY_LIMIT", 0)
MAX_CARDS        = max(10, HISTORY_LIMIT)


def _esc(value) -> str:
    """Escapa texto vindo de notícias/LLM antes de ir pro HTML (evita XSS)."""
    return html_lib.escape(str(value or ""), quote=True)


def _safe_url(url) -> str:
    """Só aceita http(s); qualquer outra coisa (javascript:, data:...) vira vazio."""
    url = str(url or "").strip()
    return _esc(url) if url.lower().startswith(("http://", "https://")) else ""


def _tags_html(tags: list[str]) -> str:
    return "".join(
        f'<span class="tag {TAG_CLASS_MAP.get(t, "tag-neutral")}">{_esc(t)}</span>'
        for t in (tags or [])
    )


def _stamp_header(html: str) -> str:
    """Atualiza 'Situação em atualização · <data>' com a data de hoje em PT."""
    return re.sub(r'(Situação em atualização · )[^\<"]+',
                  rf'\g<1>{strftime_pt(datetime.now(), "%d %b %Y")}', html)


def _build_tl_card(event: dict, idx: int, section: str = "") -> str:
    tags_html   = _tags_html(event.get("tags", []))
    source_html = ""
    url = _safe_url(event.get("url"))
    if url:
        src = _esc(event.get("source") or "fonte")
        source_html = f'<br><a class="source-link" href="{url}" target="_blank" rel="noopener">↗ {src}</a>'

    body   = (event.get("body")   or "")[:300]
    detail = (event.get("detail") or event.get("full_text") or body)[:1200]
    # Prefixo "auto_<seção>_" evita colidir com os ids ev_N dos cards estáticos
    ev_id  = f"auto_{section}_{idx}" if section else f"auto_{idx}"
    return f"""    <div class="tl-item">
      <input class="detail-toggle" type="checkbox" id="{ev_id}">
      <label class="expand-btn" for="{ev_id}">↳ expandir</label>
      <div class="expandable-body">{_esc(detail)}{source_html}</div>
      <div class="tl-card">
        <div class="tl-date">{_esc(event.get("date"))}</div>
        <div class="tl-title">{_esc(event.get("title"))}</div>
        <div class="tl-body">{_esc(body[:180])}</div>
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
        key=lambda e: e.get("_iso") or "",
        reverse=True
    )

    cards_html = "\n".join(
        _build_tl_card(ev, base_idx + i, section) for i, ev in enumerate(events_sorted[:MAX_CARDS])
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
        html = _stamp_header(html)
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
    html = _stamp_header(html)

    page_path.write_text(html, encoding="utf-8")
    print(f"  ✅ {page_file} atualizado — {len(events_sorted)} evento(s)")
    return True


def _dedup_events(events: list[dict]) -> list[dict]:
    seen, out = set(), []
    for ev in events:
        key = ev.get("url") or (ev.get("title") or "").lower()
        if key and key not in seen:
            seen.add(key)
            out.append(ev)
    return out


def _aggregate_timeline(summaries: dict) -> dict:
    """TIMELINE_AGGREGATE: a Linha do Tempo recebe os eventos de todas as seções."""
    all_events = [ev for summ in summaries.values() if isinstance(summ, dict)
                  for ev in summ.get("new_events") or []]
    if not all_events:
        return summaries
    tl = dict(summaries.get("timeline") or {})
    tl["new_events"] = _dedup_events([dict(ev) for ev in all_events])
    tl["_total_articles"] = sum(s.get("_total_articles", 0) for s in summaries.values()
                                if isinstance(s, dict))
    return {**summaries, "timeline": tl}


def _merge_history(summaries: dict) -> dict:
    """HISTORY_LIMIT > 0: junta os eventos novos aos anteriores (cache/history.json),
    sem repetir URL, mais novos primeiro, no máximo HISTORY_LIMIT por seção."""
    history = load_history()
    merged_all = dict(summaries)
    for section, summ in summaries.items():
        if not isinstance(summ, dict) or not summ.get("new_events"):
            continue
        merged = _dedup_events(list(summ["new_events"]) + history.get(section, []))
        merged.sort(key=lambda e: e.get("_iso") or "", reverse=True)
        history[section] = merged[:HISTORY_LIMIT]
        merged_all[section] = {**summ, "new_events": history[section]}
    save_history(history)
    return merged_all


def inject_all(summaries: dict):
    """Injeta todos os resumos. Alvos usa lógica especial por atacante/categoria."""
    now_str = strftime_pt(datetime.now(timezone.utc), "%d %b %Y %H:%M UTC")
    if getattr(T, "TIMELINE_AGGREGATE", False):
        summaries = _aggregate_timeline(summaries)
    if HISTORY_LIMIT:
        summaries = _merge_history(summaries)
    base_idx = 0
    updated = 0
    for section, summary in summaries.items():
        if section == T.SPECIAL_TARGETS_SECTION and isinstance(summary, dict) and summary.get("new_targets"):
            if inject_alvos(summary, PAGES_DIR / SECTION_PAGE_MAP[section]):
                updated += 1
            continue
        if isinstance(summary, dict) and summary.get("new_events"):
            ok = inject_into_page(section, summary, now_str, base_idx)
            if ok:
                updated += 1
                base_idx += len(summary.get("new_events", []))
    # Página inicial do monitor: reflete a data da última atualização real
    if updated:
        index = PAGES_DIR / "index.html"
        if index.exists():
            html = index.read_text(encoding="utf-8")
            new  = _stamp_header(html)
            if new != html:
                index.write_text(new, encoding="utf-8")
    print(f"\n  📄 {updated} página(s) HTML atualizada(s)")


# ── ALVOS PAGE SPECIAL INJECTION ──────────────────────────────────────────────

ATACANTE_CAT_ID = {"EUA": "us", "Israel": "il", "Irã": "ir", "Hezbollah": "hzb"}
CAT_ID = {"militar": "militar", "nuclear": "nuclear", "infraestrutura": "infra", "civil": "civil"}
MAX_AUTO_PER_CAT = 4   # itens automáticos por categoria; os mais antigos saem


def _build_target_item(target: dict) -> str:
    src_html = ""
    url = _safe_url(target.get("url"))
    if url:
        src = _esc(target.get("source") or "fonte")
        src_html = f' · <a class="source-link" href="{url}" target="_blank" rel="noopener">↗ {src}</a>'
    return (
        f'<div class="target-item" data-auto="1">'
        f'<div class="target-item-name">{_esc(target.get("nome"))}</div>'
        f'<div class="target-item-meta">{_esc(target.get("descricao"))}</div>'
        f'<div class="target-item-date">{_esc(target.get("date"))}{src_html}</div>'
        f'</div>'
    )


def _category_span(html: str, cat_key: str) -> tuple[int, int] | None:
    """(início, fim) do bloco <div class="target-category" id="cat-..."> … </div>."""
    m = re.search(rf'<div class="target-category" id="{re.escape(cat_key)}">', html)
    if not m:
        return None
    depth, i = 0, m.start()
    for tag in re.finditer(r"<div\b|</div>", html[m.start():]):
        depth += 1 if tag.group().startswith("<div") else -1
        if depth == 0:
            return m.start(), m.start() + tag.end()
    return None


def inject_alvos(summary: dict, page_path: Path) -> bool:
    """
    Insere novos alvos no topo da categoria certa do alvos.html (escapados, sem
    duplicar, no máx. MAX_AUTO_PER_CAT automáticos por categoria) e atualiza o
    contador. Os itens curados à mão nunca são removidos.
    """
    if not page_path.exists():
        print(f"  ⚠️  alvos.html não encontrado: {page_path}")
        return False

    html = page_path.read_text(encoding="utf-8")
    added = 0
    for t in summary.get("new_targets", []):
        atk_id, cat_id = ATACANTE_CAT_ID.get(t.get("atacante")), CAT_ID.get(t.get("categoria"))
        if not atk_id or not cat_id:
            continue
        span = _category_span(html, f"cat-{atk_id}-{cat_id}")
        if not span:
            continue
        block = html[span[0]:span[1]]

        # já existe? (mesma URL na página ou mesmo nome na categoria)
        url = _safe_url(t.get("url"))
        name = _esc(t.get("nome")).lower()
        if (url and f'href="{url}"' in html) or (name and f'>{name}<' in block.lower()):
            continue

        block = re.sub(r'\s*<div class="cat-empty">.*?</div>', "", block, count=1, flags=re.S)
        header_end = block.index("</div>", block.index('class="cat-header"')) + len("</div>")
        block = block[:header_end] + "\n        " + _build_target_item(t) + block[header_end:]

        # limita os automáticos (os mais novos ficam no topo)
        autos = list(re.finditer(r'\s*<div class="target-item" data-auto="1">.*?</div></div>', block, flags=re.S))
        for extra in reversed(autos[MAX_AUTO_PER_CAT:]):
            block = block[:extra.start()] + block[extra.end():]

        n_items = len(re.findall(r'<div class="target-item"', block))
        block = re.sub(r'(<span class="cat-count">)\d+', rf'\g<1>{n_items}', block, count=1)
        html = html[:span[0]] + block + html[span[1]:]
        added += 1

    if added:
        html = _stamp_header(html)
        page_path.write_text(html, encoding="utf-8")
        print(f"  ✅ alvos.html atualizado — {added} novo(s) alvo(s)")
    else:
        print(f"  ℹ️  alvos.html — nenhum alvo novo")
    return added > 0
