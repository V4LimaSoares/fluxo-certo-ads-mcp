"""Cliente REST mínimo do Secret Manager usado pelo job de rotação do token Meta."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime

import httpx
import pytest
import respx

from src.jobs._secret_manager import SecretManagerError, SecretManagerRest, VersaoDoSecret

_BASE = "https://secretmanager.googleapis.com/v1/projects/proj/secrets/meta-system-user-token"
_SEGREDO = "EAAvalorSECRETO"


async def _token_gcp() -> str:
    return "ya29.gcp"


def _versao(n: int, estado: str = "ENABLED", criada: str = "2026-12-01T10:00:00.123456Z") -> dict:
    return {"name": f"projects/proj/secrets/s/versions/{n}", "createTime": criada, "state": estado}


@pytest.mark.asyncio
@respx.mock
async def test_listar_segue_paginacao_e_ordena_desc() -> None:
    rota = respx.get(f"{_BASE}/versions")
    rota.side_effect = [
        httpx.Response(200, json={"versions": [_versao(1), _versao(3)], "nextPageToken": "p2"}),
        httpx.Response(200, json={"versions": [_versao(2, "DISABLED")]}),
    ]
    async with httpx.AsyncClient() as http:
        sm = SecretManagerRest(http, projeto="proj", token_gcp=_token_gcp)
        versoes = await sm.listar_versoes("meta-system-user-token")
    assert [v.numero for v in versoes] == [3, 2, 1]
    assert versoes[1].estado == "DISABLED"
    assert versoes[0].criada_em == datetime(2026, 12, 1, 10, 0, 0, 123456, tzinfo=UTC)
    assert rota.calls[1].request.url.params["pageToken"] == "p2"
    assert rota.calls[0].request.headers["Authorization"] == "Bearer ya29.gcp"


@pytest.mark.asyncio
@respx.mock
async def test_acessar_decodifica_e_tira_espaco() -> None:
    dado = base64.b64encode(b" tok\n").decode()
    respx.get(f"{_BASE}/versions/latest:access").mock(
        return_value=httpx.Response(200, json={"payload": {"data": dado}})
    )
    async with httpx.AsyncClient() as http:
        sm = SecretManagerRest(http, projeto="proj", token_gcp=_token_gcp)
        assert await sm.acessar("meta-system-user-token") == "tok"


@pytest.mark.asyncio
@respx.mock
async def test_adicionar_versao_manda_payload_no_corpo() -> None:
    rota = respx.post(f"{_BASE}:addVersion").mock(
        return_value=httpx.Response(200, json=_versao(4, criada="2026-12-05T12:00:00Z"))
    )
    async with httpx.AsyncClient() as http:
        sm = SecretManagerRest(http, projeto="proj", token_gcp=_token_gcp)
        v = await sm.adicionar_versao("meta-system-user-token", _SEGREDO)
    corpo = json.loads(rota.calls[0].request.content)
    assert base64.b64decode(corpo["payload"]["data"]).decode() == _SEGREDO
    assert _SEGREDO not in str(rota.calls[0].request.url)
    assert v == VersaoDoSecret(
        nome="projects/proj/secrets/s/versions/4",
        numero=4,
        criada_em=datetime(2026, 12, 5, 12, 0, tzinfo=UTC),
        estado="ENABLED",
    )


@pytest.mark.asyncio
@respx.mock
async def test_desabilitar_posta_no_nome_da_versao() -> None:
    rota = respx.post(
        "https://secretmanager.googleapis.com/v1/projects/proj/secrets/s/versions/2:disable"
    ).mock(return_value=httpx.Response(200, json=_versao(2, "DISABLED")))
    v = VersaoDoSecret(
        nome="projects/proj/secrets/s/versions/2",
        numero=2,
        criada_em=datetime(2026, 1, 1, tzinfo=UTC),
        estado="ENABLED",
    )
    async with httpx.AsyncClient() as http:
        await SecretManagerRest(http, projeto="proj", token_gcp=_token_gcp).desabilitar(v)
    assert rota.called


@pytest.mark.asyncio
@respx.mock
async def test_erro_http_vira_erro_sem_o_valor() -> None:
    respx.post(f"{_BASE}:addVersion").mock(
        return_value=httpx.Response(403, json={"error": {"status": "PERMISSION_DENIED"}})
    )
    async with httpx.AsyncClient() as http:
        sm = SecretManagerRest(http, projeto="proj", token_gcp=_token_gcp)
        with pytest.raises(SecretManagerError) as exc:
            await sm.adicionar_versao("meta-system-user-token", _SEGREDO)
    assert "403" in str(exc.value)
    assert _SEGREDO not in str(exc.value)
