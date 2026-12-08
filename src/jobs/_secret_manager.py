"""Cliente REST mínimo do Secret Manager, só para o job de rotação do token Meta.

O serviço lê o token pelo volume montado; o job precisa listar versões, gravar e
desabilitar, o que o volume não dá. REST com `httpx` e credencial ADC de `google-auth`
(já instalado via `google-ads`): nenhuma dependência nova. O valor do secret nunca entra
em URL nem em mensagem de erro.
"""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, cast

import httpx

_BASE = "https://secretmanager.googleapis.com/v1"
EstadoDaVersao = Literal["ENABLED", "DISABLED", "DESTROYED"]


class SecretManagerError(Exception):
    """Falha numa chamada ao Secret Manager (status HTTP e operação, nunca o valor)."""


@dataclass(frozen=True)
class VersaoDoSecret:
    nome: str
    numero: int
    criada_em: datetime
    estado: EstadoDaVersao


def _parse_instante(texto: str) -> datetime:
    # RFC 3339 com fração de até 9 dígitos; `fromisoformat` aceita até 6.
    base, _, resto = texto.rstrip("Z").partition(".")
    frac = (resto + "000000")[:6] if resto else "000000"
    return datetime.fromisoformat(f"{base}.{frac}").replace(tzinfo=UTC)


def _versao(bruto: dict[str, Any]) -> VersaoDoSecret:
    nome = str(bruto["name"])
    return VersaoDoSecret(
        nome=nome,
        numero=int(nome.rsplit("/", 1)[1]),
        criada_em=_parse_instante(str(bruto["createTime"])),
        estado=cast(EstadoDaVersao, bruto["state"]),
    )


class SecretManagerRest:
    def __init__(
        self,
        http: httpx.AsyncClient,
        *,
        projeto: str,
        token_gcp: Callable[[], Awaitable[str]],
    ) -> None:
        self._http = http
        self._projeto = projeto
        self._token_gcp = token_gcp

    def _secret(self, secret: str) -> str:
        return f"{_BASE}/projects/{self._projeto}/secrets/{secret}"

    async def _chamar(self, metodo: str, url: str, operacao: str, **kwargs: Any) -> dict[str, Any]:
        cabecalhos = {"Authorization": f"Bearer {await self._token_gcp()}"}
        resp = await self._http.request(metodo, url, headers=cabecalhos, timeout=30.0, **kwargs)
        if resp.status_code != 200:
            raise SecretManagerError(
                f"Secret Manager: {operacao} falhou com HTTP {resp.status_code}"
            )
        corpo = resp.json()
        return corpo if isinstance(corpo, dict) else {}

    async def listar_versoes(self, secret: str) -> list[VersaoDoSecret]:
        versoes: list[VersaoDoSecret] = []
        pagina: str | None = None
        while True:
            params = {"pageToken": pagina} if pagina else {}
            corpo = await self._chamar(
                "GET", f"{self._secret(secret)}/versions", "listar versoes", params=params
            )
            versoes.extend(_versao(v) for v in corpo.get("versions", []))
            pagina = corpo.get("nextPageToken")
            if not pagina:
                break
        return sorted(versoes, key=lambda v: v.numero, reverse=True)

    async def acessar(self, secret: str, versao: str = "latest") -> str:
        corpo = await self._chamar(
            "GET", f"{self._secret(secret)}/versions/{versao}:access", "acessar versao"
        )
        dado = str(corpo.get("payload", {}).get("data", ""))
        return base64.b64decode(dado).decode("utf-8").strip()

    async def adicionar_versao(self, secret: str, valor: str) -> VersaoDoSecret:
        dado = base64.b64encode(valor.encode("utf-8")).decode("ascii")
        corpo = await self._chamar(
            "POST",
            f"{self._secret(secret)}:addVersion",
            "gravar versao",
            json={"payload": {"data": dado}},
        )
        return _versao(corpo)

    async def desabilitar(self, versao: VersaoDoSecret) -> None:
        await self._chamar("POST", f"{_BASE}/{versao.nome}:disable", "desabilitar versao")


async def token_gcp_adc() -> str:
    """Token OAuth da conta de serviço do job (ADC), renovado em thread."""
    import google.auth
    import google.auth.transport.requests

    def _obter() -> str:
        cred, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        cred.refresh(google.auth.transport.requests.Request())  # type: ignore[no-untyped-call]
        return str(cred.token)

    return await asyncio.to_thread(_obter)
