"""
Temas do AutoNews.

Cada tema é um módulo em topics/<nome>.py com TUDO que é específico do assunto
(queries, palavras-chave, seções, prompts, tags, páginas, cache). O resto do
pipeline (scraper, processadores, injeção no HTML) é genérico e lê daqui.

O tema ativo vem da variável de ambiente AUTONEWS_TOPIC (o main.py a define a
partir de --topic antes de importar o resto). Padrão: "iran".

Para criar um tema novo:
    1. copie topics/ia.py para topics/<novo>.py e ajuste as constantes;
    2. crie a pasta de páginas (PAGES_DIR) com um HTML por seção, cada um com
       o marcador <!-- INSERT:<seção> --> (a timeline usa id="main-timeline"
       e <!-- TIMELINE-INSERT -->);
    3. rode: python main.py --topic <novo>
"""
import importlib
import os
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def available() -> list[str]:
    return sorted(p.stem for p in Path(__file__).parent.glob("*.py")
                  if not p.stem.startswith("_"))


def load(name: str):
    if not re.fullmatch(r"[a-z0-9_]+", name or "") or name not in available():
        raise SystemExit(f"Tema desconhecido: {name!r}. Disponíveis: {', '.join(available())}")
    return importlib.import_module(f"topics.{name}")


TOPIC = load(os.getenv("AUTONEWS_TOPIC", "iran"))
