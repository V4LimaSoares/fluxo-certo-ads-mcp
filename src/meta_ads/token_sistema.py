"""Chamadas Graph sobre o próprio token do system user: inspecionar, renovar, revogar.

Usadas só pelo job de rotação (spec 2026-12-05). Transporte:
- token do system user no header `Authorization: Bearer`;
- `client_secret` no CORPO de POST (`oauth/access_token`, `oauth/revoke`);
- `debug_token` só aceita GET (medido, F190): o app token `app_id|app_secret` vai no
  header e o `input_token` (objeto inspecionado, não credencial do chamador) na query.
  O logger do httpx fica em WARNING (`src/logging.py`, F82).
Mensagens de erro carregam código e tipo da Graph, nunca o corpo: o corpo pode ecoar
credencial.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

import httpx

from src.meta_ads.client import META_GRAPH_BASE_URL

ESCOPOS_ESPERADOS: frozenset[str] = frozenset(
    {"ads_read", "business_management", "pages_show_list", "pages_read_engagement"}
)
# Escopos que a Meta acrescenta sozinha ao token e não são concessão nossa. Preenchido
# pela sonda (`scripts/probe_meta_token_renovacao.py`), com a data da medição.
ESCOPOS_TOLERADOS: frozenset[str] = frozenset()

_TIMEOUT = 30.0
_CODIGO_TOKEN_INVALIDO = 190


class MetaTokenError(Exception):
    """Falha numa chamada sobre o token (operação, HTTP e código Graph; nunca valores)."""


@dataclass(frozen=True)
class InfoDoToken:
    valido: bool
    app_id: str | None
    expira_em: datetime | None  # None = a Meta diz que não expira (expires_at 0)
    escopos: frozenset[str]


def _codigo(resp: httpx.Response) -> tuple[int | None, str | None]:
    try:
        corpo: Any = resp.json()
    except ValueError:
        return None, None
    err = corpo.get("error") if isinstance(corpo, dict) else None
    if not isinstance(err, dict):
        return None, None
    codigo = err.get("code")
    return (codigo if isinstance(codigo, int) else None), (
        str(err["type"]) if err.get("type") else None
    )


def _falha(operacao: str, resp: httpx.Response) -> MetaTokenError:
    codigo, tipo = _codigo(resp)
    return MetaTokenError(
        f"Meta: {operacao} falhou (HTTP {resp.status_code}, code={codigo}, type={tipo})"
    )


def violacoes(info: InfoDoToken, *, app_id: str) -> list[str]:
    """O que torna o token inaceitável. Escopo a MENOS não é violação: a tool que
    precisar dele falha sozinha, com mensagem que diz o escopo."""
    problemas: list[str] = []
    if not info.valido:
        return ["token inválido para a Meta"]
    if info.app_id != app_id:
        problemas.append(f"token de outro app ({info.app_id})")
    if info.expira_em is None:
        problemas.append("token não expira (gere com validade de 60 dias)")
    sobrando = info.escopos - ESCOPOS_ESPERADOS - ESCOPOS_TOLERADOS
    if sobrando:
        problemas.append(f"escopos além dos 4 esperados: {', '.join(sorted(sobrando))}")
    return problemas


async def inspecionar(
    http: httpx.AsyncClient, *, token: str, app_id: str, app_secret: str
) -> InfoDoToken:
    resp = await http.get(
        f"{META_GRAPH_BASE_URL}/debug_token",
        params={"input_token": token},
        headers={"Authorization": f"Bearer {app_id}|{app_secret}"},
        timeout=_TIMEOUT,
    )
    if resp.status_code != 200:
        raise _falha("inspecionar token", resp)
    dados = resp.json().get("data") or {}
    expira = dados.get("expires_at")
    return InfoDoToken(
        valido=dados.get("is_valid") is True,
        app_id=str(dados["app_id"]) if dados.get("app_id") is not None else None,
        expira_em=(
            datetime.fromtimestamp(int(expira), tz=UTC)
            if isinstance(expira, int) and expira
            else None
        ),
        escopos=frozenset(str(s) for s in dados.get("scopes") or []),
    )


async def conferir_me(http: httpx.AsyncClient, *, token: str) -> None:
    resp = await http.get(
        f"{META_GRAPH_BASE_URL}/me",
        params={"fields": "id"},
        headers={"Authorization": f"Bearer {token}"},
        timeout=_TIMEOUT,
    )
    if resp.status_code != 200:
        raise _falha("conferir /me", resp)


async def renovar(http: httpx.AsyncClient, *, token: str, app_id: str, app_secret: str) -> str:
    resp = await http.post(
        f"{META_GRAPH_BASE_URL}/oauth/access_token",
        data={
            "grant_type": "fb_exchange_token",
            "client_id": app_id,
            "client_secret": app_secret,
            "fb_exchange_token": token,
            "set_token_expires_in_60_days": "true",
        },
        timeout=_TIMEOUT,
    )
    if resp.status_code != 200:
        raise _falha("renovar token", resp)
    novo = str(resp.json().get("access_token") or "")
    if not novo:
        raise MetaTokenError("Meta: renovar token devolveu resposta sem access_token")
    return novo


async def revogar(
    http: httpx.AsyncClient, *, token: str, app_id: str, app_secret: str
) -> Literal["revogado", "ja_invalido"]:
    resp = await http.post(
        f"{META_GRAPH_BASE_URL}/oauth/revoke",
        data={"client_id": app_id, "client_secret": app_secret, "revoke_token": token},
        headers={"Authorization": f"Bearer {token}"},
        timeout=_TIMEOUT,
    )
    if resp.status_code == 200:
        return "revogado"
    if _codigo(resp)[0] == _CODIGO_TOKEN_INVALIDO:
        return "ja_invalido"
    raise _falha("revogar token", resp)
