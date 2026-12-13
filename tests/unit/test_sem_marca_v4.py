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


# Prefixo antigo do design system e do JS (frente 1, PR 2): "v4" + "-", "--v4" + "-",
# "data-v4" + "-", dataset.v4X, identificadores v4Camel/_v4Camel, variáveis V4_... e v4_....
# (Escrito em pedaços para a troca automática não reescrever este comentário.)
_RAIZES_PREFIXO = ("src", "scripts", "tests", "tailwind.config.js", ".github")
_PREFIXO_V4 = re.compile(
    r"(?:--|data-)?\bv4-[A-Za-z0-9_-]*|dataset\.v4[A-Z]\w*|\b_?v4[A-Z]\w*|\b_?V4_[A-Z_]+"
    r"|\b_?v4_[a-z_]+|\bcom\.v4company/\w+"
)
# Contratos que mantêm o nome de propósito (spec, "Não-objetivos"): serviço, jobs, SAs, secrets e
# revisões `v4-ads-mcp*`; o plugin externo de skills `v4-trafego*`; o apelido do servidor no
# cliente MCP (`v4-ads` vira o prefixo `mcp__v4-ads__*` que a config e as skills usam); a chave
# `com.v4company/bucket` do `_meta` servido; os 4 cookies.
_COOKIES = ("v4_panel_session", "v4_oauth_nonce", "v4_attempted_email", "v4_session_flash_token")
_EXATOS = ("v4-ads", "com.v4company/bucket", *_COOKIES)
# Piso de ocorrências por família, medido em 12/12. Um find-and-replace que renomeia UM uso de
# contrato no meio de dezenas faz a contagem cair abaixo do piso. Uso novo de contrato sobe a
# contagem e não quebra; contrato removido de propósito exige baixar o piso no mesmo commit.
_PISO_POR_FAMILIA = {
    "v4-ads-mcp": 139,
    "v4-trafego": 2,
    "v4-ads": 11,
    "com.v4company/bucket": 100,
    "v4_panel_session": 3,
    "v4_oauth_nonce": 2,
    "v4_attempted_email": 6,
    "v4_session_flash_token": 4,
}


def _familia_de_contrato(token: str) -> str | None:
    if token in _EXATOS:
        return token
    for prefixo in ("v4-ads-mcp", "v4-trafego"):
        if token.startswith(prefixo):
            return prefixo
    return None


def _contar_prefixo_v4() -> tuple[list[str], dict[str, int]]:
    violacoes: list[str] = []
    contagem: dict[str, int] = dict.fromkeys(_PISO_POR_FAMILIA, 0)
    for arquivo in _arquivos_rastreados(_RAIZES_PREFIXO):
        rel = arquivo.relative_to(RAIZ).as_posix()
        texto = arquivo.read_text(encoding="utf-8", errors="replace")
        for n, linha in enumerate(texto.splitlines(), start=1):
            for m in _PREFIXO_V4.finditer(linha):
                familia = _familia_de_contrato(m.group(0))
                if familia is None:
                    violacoes.append(f"{rel}:{n}: {m.group(0)}")
                else:
                    contagem[familia] += 1
    return violacoes, contagem


def test_prefixo_v4_so_em_contratos() -> None:
    violacoes, _ = _contar_prefixo_v4()
    assert violacoes == [], f"{len(violacoes)} ocorrência(s):\n" + "\n".join(violacoes[:200])


def test_contratos_v4_nao_encolhem() -> None:
    _, contagem = _contar_prefixo_v4()
    abaixo = {f: (contagem[f], piso) for f, piso in _PISO_POR_FAMILIA.items() if contagem[f] < piso}
    assert abaixo == {}, f"contrato renomeado? (achado, piso): {abaixo}"
    # Toda família precisa existir: piso zero não é permitido.
    assert all(piso > 0 for piso in _PISO_POR_FAMILIA.values())


def test_nenhum_arquivo_com_v4_no_nome() -> None:
    com_v4 = [
        p.relative_to(RAIZ).as_posix()
        for p in _arquivos_rastreados(("src/web", "scripts"))
        if re.search(r"v4[-_]|_v4", p.name)
    ]
    assert com_v4 == []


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
