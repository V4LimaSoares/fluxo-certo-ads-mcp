"""Guards do rebrand V4 → Fluxo Certo (spec 2026-12-12-rebrand-nomes-fc-design.md).

O produto deixou de ser da V4 em 25/11/2026. Este arquivo impede a marca de voltar como
marca do produto ou de regra em texto do repositório ("V4 invariant", "gestor V4").
"V4" como fato histórico continua permitido ("MCC da V4", conta "CA - V4 Lima Soares").

As descrições servidas ao assistente já têm guard próprio, de 25/11:
`test_paginas_publicas_sem_v4.py::test_descricoes_das_tools_sem_v4`.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
_ESTE_ARQUIVO = Path(__file__).resolve()

_RAIZES_TEXTO = (
    "src",
    "scripts",
    "tests",
    "pyproject.toml",
    "AGENTS.md",
    ".claude/agents",
    ".codex/agents",
)
# Migration commitada não se edita (hook); o texto dela é histórico. O guard das páginas
# públicas lista as marcas proibidas como dado.
_FORA_DO_TEXTO = ("src/db/migrations/", "tests/unit/test_paginas_publicas_sem_v4.py")
_MARCA = re.compile(r"\bV4\b")
# "marca antiga" marca a linha que cita a marca de propósito (assert de ausência, relato de bug).
_HISTORICO = re.compile(
    r"\b(da|na|pela|pra|para a|ex-)\s+V4\b|V4 Lima Soares|v4company|marca antiga"
)
_BINARIOS = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".woff", ".woff2", ".pyc"}


def _arquivos_rastreados(raizes: tuple[str, ...]) -> list[Path]:
    """Arquivos de texto rastreados pelo git sob `raizes`, sem este próprio teste."""
    saida = subprocess.run(
        ["git", "ls-files", "--", *raizes],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    caminhos = [RAIZ / linha for linha in saida.splitlines() if linha]
    return [
        p
        for p in caminhos
        if p.resolve() != _ESTE_ARQUIVO and p.suffix.lower() not in _BINARIOS and p.is_file()
    ]


def test_textos_nao_usam_v4_como_marca() -> None:
    violacoes: list[str] = []
    for arquivo in _arquivos_rastreados(_RAIZES_TEXTO):
        rel = arquivo.relative_to(RAIZ).as_posix()
        if rel.startswith(_FORA_DO_TEXTO):
            continue
        texto = arquivo.read_text(encoding="utf-8", errors="replace")
        for n, linha in enumerate(texto.splitlines(), start=1):
            if _MARCA.search(linha) and not _HISTORICO.search(linha):
                violacoes.append(f"{rel}:{n}: {linha.strip()}")
    assert violacoes == [], f"{len(violacoes)} ocorrência(s):\n" + "\n".join(violacoes)
