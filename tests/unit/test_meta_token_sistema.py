"""Inspeção, renovação e revogação do token do system user Meta (Graph)."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest
import respx

from src.meta_ads import token_sistema as ts
from src.meta_ads.client import META_GRAPH_BASE_URL

_TOKEN = "EAAtokenATUAL"
_NOVO = "EAAtokenNOVO"
_SEGREDO = "segredoDOapp"
_APP = "1522411803012799"


def _info(**kw: object) -> ts.InfoDoToken:
    base: dict[str, object] = {
        "valido": True,
        "app_id": _APP,
        "expira_em": datetime(2027, 1, 1, tzinfo=UTC),
        "escopos": ts.ESCOPOS_ESPERADOS,
    }
    base.update(kw)
    return ts.InfoDoToken(**base)  # type: ignore[arg-type]


def test_escopos_esperados_sao_os_4() -> None:
    assert (
        frozenset({"ads_read", "business_management", "pages_show_list", "pages_read_engagement"})
        == ts.ESCOPOS_ESPERADOS
    )


def test_conforme_nao_tem_violacao() -> None:
    assert ts.violacoes(_info(), app_id=_APP) == []


@pytest.mark.parametrize(
    ("campos", "trecho"),
    [
        ({"valido": False}, "inválido"),
        ({"app_id": "999"}, "outro app"),
        ({"expira_em": None}, "não expira"),
        ({"escopos": ts.ESCOPOS_ESPERADOS | {"ads_management"}}, "ads_management"),
    ],
)
def test_violacoes(campos: dict[str, object], trecho: str) -> None:
    v = ts.violacoes(_info(**campos), app_id=_APP)
    assert len(v) == 1 and trecho in v[0]


def test_escopo_a_menos_nao_e_violacao() -> None:
    assert ts.violacoes(_info(escopos=frozenset({"ads_read"})), app_id=_APP) == []


@pytest.mark.asyncio
@respx.mock
async def test_inspecionar_le_validade_app_e_escopos() -> None:
    rota = respx.get(f"{META_GRAPH_BASE_URL}/debug_token").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "is_valid": True,
                    "app_id": _APP,
                    "expires_at": 1798761600,
                    "scopes": ["ads_read", "business_management"],
                }
            },
        )
    )
    async with httpx.AsyncClient() as http:
        info = await ts.inspecionar(http, token=_TOKEN, app_id=_APP, app_secret=_SEGREDO)
    assert info == ts.InfoDoToken(
        valido=True,
        app_id=_APP,
        expira_em=datetime(2027, 1, 1, tzinfo=UTC),
        escopos=frozenset({"ads_read", "business_management"}),
    )
    req = rota.calls[0].request
    assert req.headers["Authorization"] == f"Bearer {_APP}|{_SEGREDO}"
    assert req.url.params["input_token"] == _TOKEN
    assert _SEGREDO not in str(req.url)


@pytest.mark.asyncio
@respx.mock
async def test_expires_at_zero_e_nao_expira() -> None:
    respx.get(f"{META_GRAPH_BASE_URL}/debug_token").mock(
        return_value=httpx.Response(
            200, json={"data": {"is_valid": True, "app_id": _APP, "expires_at": 0, "scopes": []}}
        )
    )
    async with httpx.AsyncClient() as http:
        info = await ts.inspecionar(http, token=_TOKEN, app_id=_APP, app_secret=_SEGREDO)
    assert info.expira_em is None


@pytest.mark.asyncio
@respx.mock
async def test_renovar_posta_no_corpo_e_devolve_o_novo() -> None:
    rota = respx.post(f"{META_GRAPH_BASE_URL}/oauth/access_token").mock(
        return_value=httpx.Response(200, json={"access_token": _NOVO, "expires_in": 5184000})
    )
    async with httpx.AsyncClient() as http:
        novo = await ts.renovar(http, token=_TOKEN, app_id=_APP, app_secret=_SEGREDO)
    assert novo == _NOVO
    req = rota.calls[0].request
    assert str(req.url) == f"{META_GRAPH_BASE_URL}/oauth/access_token"
    corpo = dict(httpx.QueryParams(req.content.decode()))
    assert corpo == {
        "grant_type": "fb_exchange_token",
        "client_id": _APP,
        "client_secret": _SEGREDO,
        "fb_exchange_token": _TOKEN,
        "set_token_expires_in_60_days": "true",
    }


@pytest.mark.asyncio
@respx.mock
async def test_revogar_posta_no_corpo() -> None:
    rota = respx.post(f"{META_GRAPH_BASE_URL}/oauth/revoke").mock(
        return_value=httpx.Response(200, json={"success": True})
    )
    async with httpx.AsyncClient() as http:
        r = await ts.revogar(http, token=_TOKEN, app_id=_APP, app_secret=_SEGREDO)
    assert r == "revogado"
    req = rota.calls[0].request
    assert str(req.url) == f"{META_GRAPH_BASE_URL}/oauth/revoke"
    assert dict(httpx.QueryParams(req.content.decode()))["revoke_token"] == _TOKEN


@pytest.mark.asyncio
@respx.mock
async def test_revogar_token_ja_invalido() -> None:
    respx.post(f"{META_GRAPH_BASE_URL}/oauth/revoke").mock(
        return_value=httpx.Response(400, json={"error": {"code": 190, "type": "OAuthException"}})
    )
    async with httpx.AsyncClient() as http:
        r = await ts.revogar(http, token=_TOKEN, app_id=_APP, app_secret=_SEGREDO)
    assert r == "ja_invalido"


@pytest.mark.asyncio
@respx.mock
async def test_erro_nao_carrega_segredo_nem_token() -> None:
    respx.post(f"{META_GRAPH_BASE_URL}/oauth/access_token").mock(
        return_value=httpx.Response(
            400,
            json={"error": {"code": 100, "message": f"bad client_secret={_SEGREDO} {_TOKEN}"}},
        )
    )
    async with httpx.AsyncClient() as http:
        with pytest.raises(ts.MetaTokenError) as exc:
            await ts.renovar(http, token=_TOKEN, app_id=_APP, app_secret=_SEGREDO)
    assert _SEGREDO not in str(exc.value) and _TOKEN not in str(exc.value)
    assert "100" in str(exc.value)


@pytest.mark.asyncio
@respx.mock
async def test_conferir_me_usa_header_e_erra_em_falha() -> None:
    rota = respx.get(f"{META_GRAPH_BASE_URL}/me").mock(
        side_effect=[httpx.Response(200, json={"id": "1"}), httpx.Response(401, json={})]
    )
    async with httpx.AsyncClient() as http:
        await ts.conferir_me(http, token=_NOVO)
        with pytest.raises(ts.MetaTokenError):
            await ts.conferir_me(http, token=_NOVO)
    assert rota.calls[0].request.headers["Authorization"] == f"Bearer {_NOVO}"
    assert _NOVO not in str(rota.calls[0].request.url)
