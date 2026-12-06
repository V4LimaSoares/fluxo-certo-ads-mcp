"""Token do system user Meta: a única porta de leitura (spec 2026-12-05, rotação).

Em produção o secret `meta-system-user-token:latest` vem montado como ARQUIVO
(`META_SYSTEM_USER_TOKEN_FILE`): o Cloud Run busca a versão mais recente a cada leitura
do volume, então o token que o job de rotação grava passa a valer sem deploy. Env var
seria resolvida só na subida da instância.

Cache de `TTL_SEGUNDOS` para não ler o volume a cada chamada da Graph. O job de rotação
só revoga o token anterior 1 hora depois de gravar o novo, folga muito maior que o TTL.

Sem arquivo configurado (desenvolvimento, testes), vale `META_SYSTEM_USER_TOKEN`.
Arquivo ausente ou ilegível devolve `""`: o mesmo "não configurado" de sempre, que os
leitores já traduzem em erro amigável.
"""

from __future__ import annotations

import time
from pathlib import Path

import structlog

from src.config import Settings, get_settings

log = structlog.get_logger(__name__)

TTL_SEGUNDOS = 60
_relogio = time.monotonic
_cache: tuple[str, float] | None = None


def _limpar_cache() -> None:
    """Só para testes."""
    global _cache
    _cache = None


def token_do_system_user(settings: Settings | None = None) -> str:
    """`settings` = as que o chamador ja leu (mesma fonte nos testes que as substituem)."""
    global _cache
    settings = settings if settings is not None else get_settings()
    arquivo = settings.meta_system_user_token_file
    if not arquivo:
        return settings.meta_system_user_token.strip()
    agora = _relogio()
    if _cache is not None and agora - _cache[1] < TTL_SEGUNDOS:
        return _cache[0]
    try:
        valor = Path(arquivo).read_text(encoding="utf-8").strip()
    except OSError as e:
        log.warning("meta_token_arquivo_ilegivel", caminho=arquivo, erro=type(e).__name__)
        return ""
    _cache = (valor, agora)
    return valor
