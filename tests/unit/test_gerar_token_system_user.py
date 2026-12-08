"""Geração do token do system user com `scope` explícito (o painel do BM não deixa reduzir)."""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path

import httpx
import pytest
import respx

from scripts import gerar_token_system_user as gerar
from src.meta_ads.client import META_GRAPH_BASE_URL

_ADMIN = "EAAadminDOgestor"
_SEGREDO = "segredoDOapp"
_NOVO = "EAAnovoDOsistema"
_SU = "61590110716028"
_APP = "1522411803012799"


def _argv(tmp_path: Path) -> list[str]:
    admin = tmp_path / "admin.txt"
    admin.write_text(_ADMIN + "\n", encoding="utf-8")
    seg = tmp_path / "seg.txt"
    seg.write_text(_SEGREDO, encoding="utf-8")
    return [
        "--system-user-id",
        _SU,
        "--app-id",
        _APP,
        "--admin-token-file",
        str(admin),
        "--app-secret-file",
        str(seg),
        "--saida",
        str(tmp_path / "novo.txt"),
    ]


def _mock_debug(escopos: list[str]) -> respx.Route:
    return respx.get(f"{META_GRAPH_BASE_URL}/debug_token").mock(
        return_value=httpx.Response(
            200, json={"data": {"is_valid": True, "expires_at": 1801939130, "scopes": escopos}}
        )
    )


@respx.mock
def test_pede_so_os_4_escopos_com_60_dias_e_grava_sem_imprimir(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rota = respx.post(f"{META_GRAPH_BASE_URL}/{_SU}/access_tokens").mock(
        return_value=httpx.Response(200, json={"access_token": _NOVO})
    )
    _mock_debug(["ads_read", "business_management", "pages_show_list", "pages_read_engagement"])
    assert gerar.main(_argv(tmp_path)) == 0

    req = rota.calls[0].request
    corpo = dict(httpx.QueryParams(req.content.decode()))
    assert corpo["business_app"] == _APP
    assert corpo["scope"].split(",") == [
        "ads_read",
        "business_management",
        "pages_show_list",
        "pages_read_engagement",
    ]
    assert corpo["set_token_expires_in_60_days"] == "true"
    esperado = hmac.new(_SEGREDO.encode(), _ADMIN.encode(), hashlib.sha256).hexdigest()
    assert corpo["appsecret_proof"] == esperado
    assert req.headers["Authorization"] == f"Bearer {_ADMIN}"
    for valor in (_ADMIN, _SEGREDO):
        assert valor not in str(req.url)
    assert (tmp_path / "novo.txt").read_text(encoding="utf-8") == _NOVO
    saida = capsys.readouterr().out
    for valor in (_ADMIN, _SEGREDO, _NOVO):
        assert valor not in saida


@respx.mock
def test_erro_da_meta_sai_1_sem_gravar_e_sem_ecoar_segredo(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    respx.post(f"{META_GRAPH_BASE_URL}/{_SU}/access_tokens").mock(
        return_value=httpx.Response(
            400, json={"error": {"code": 100, "message": f"bad {_ADMIN} {_SEGREDO}"}}
        )
    )
    assert gerar.main(_argv(tmp_path)) == 1
    assert not (tmp_path / "novo.txt").exists()
    saida = capsys.readouterr().out
    assert "code=100" in saida
    assert _ADMIN not in saida and _SEGREDO not in saida


@respx.mock
def test_relata_os_escopos_medidos_nao_os_pedidos(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A Meta ignora `scope=` (medido 08/12/2026): o relato vem do debug_token."""
    respx.post(f"{META_GRAPH_BASE_URL}/{_SU}/access_tokens").mock(
        return_value=httpx.Response(200, json={"access_token": _NOVO})
    )
    rota = _mock_debug(
        [
            "ads_read",
            "business_management",
            "pages_show_list",
            "pages_read_engagement",
            "ads_management",
        ]
    )
    assert gerar.main(_argv(tmp_path)) == 0
    req = rota.calls[0].request
    assert req.url.params["input_token"] == _NOVO
    assert req.headers["Authorization"] == f"Bearer {_APP}|{_SEGREDO}"
    saida = capsys.readouterr().out
    assert "5 escopos medidos" in saida
    assert "ads_management" in saida
    assert "token com ads_read" not in saida
    for valor in (_ADMIN, _SEGREDO, _NOVO):
        assert valor not in saida
